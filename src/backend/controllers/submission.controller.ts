import { Router } from 'express';
import type { Request, RequestHandler, Response } from 'express';
import type { Pool, PoolClient } from 'pg';
import { calculateTotal, gradeSubmission } from '../models/grading.service';
import type { SubmittedAnswer } from '../models/grading.service';
import {
  createSubmission,
  findByQuizAndUser,
  findInProgress,
  findSubmissionById,
  getQuizForExam,
  getQuizQuestions,
  markGraded,
} from '../models/submission.model';
import type { QuizInfo, QuizQuestion, Submission } from '../models/submission.model';
import { getAnswerItemsBySubmission, saveAnswerItems } from '../models/answerItem.model';

/* ------------------------------------------------------------------ */
/* INTEGRATION POINTS (what I expect from teammates)                   */
/* ------------------------------------------------------------------ */

/** Eyad: after verifyJWT, the token's user_id and role are on req.user. */
export interface AuthUser {
  userId: number;
  role: 'Admin' | 'Instructor' | 'Student';
}
type AuthedRequest = Request & { user?: AuthUser };

/** Eyad: quizAccess.model.verifyPasscode, adapted to this shape. */
export type VerifyPasscode = (quizId: number, passcode: string | undefined) => Promise<boolean>;

export interface SubmissionControllerDeps {
  pool: Pool;
  verifyJWT: RequestHandler; // Eyad
  requireRole: (...roles: AuthUser['role'][]) => RequestHandler; // Eyad
  verifyPasscode: VerifyPasscode; // Eyad
}

/* ------------------------------------------------------------------ */
/* Helpers                                                             */
/* ------------------------------------------------------------------ */

class HttpError extends Error {
  constructor(public readonly status: number, message: string) {
    super(message);
  }
}

const parseId = (raw: string | string[] | undefined): number | null => {
  if (typeof raw !== 'string' || !/^\d+$/.test(raw)) return null;
  const id = Number(raw);
  return Number.isSafeInteger(id) && id > 0 ? id : null;
};

const requireUser = (req: AuthedRequest): AuthUser => {
  if (!req.user) throw new HttpError(401, 'Authentication required');
  return req.user;
};

/** The server owns the clock: deadline = started_at + duration. */
const deadlineOf = (submission: Submission, quiz: QuizInfo): number =>
  submission.startedAt.getTime() + quiz.durationMinutes * 60_000;

const remainingSecondsOf = (submission: Submission, quiz: QuizInfo): number =>
  Math.max(0, Math.floor((deadlineOf(submission, quiz) - Date.now()) / 1000));

/** Exam payload for the student: the answer key (correctAnswer) is never included. */
function buildStartPayload(
  submission: Submission,
  quiz: QuizInfo,
  questions: QuizQuestion[],
  resumed: boolean,
) {
  return {
    resumed,
    submission: {
      submissionId: submission.submissionId,
      quizId: submission.quizId,
      status: submission.status,
      startedAt: submission.startedAt,
    },
    quiz: {
      quizId: quiz.quizId,
      title: quiz.title,
      durationMinutes: quiz.durationMinutes,
      totalPoints: questions.reduce((sum, q) => sum + q.points, 0),
    },
    remainingSeconds: remainingSecondsOf(submission, quiz),
    questions: questions.map((q) => ({
      questionId: q.questionId,
      questionText: q.questionText,
      type: q.type,
      points: q.points,
      options: q.type === 'TF' && q.options.length === 0 ? ['True', 'False'] : q.options,
    })),
  };
}

function parseAnswers(body: unknown): SubmittedAnswer[] {
  const raw = (body as { answers?: unknown } | null)?.answers;
  if (!Array.isArray(raw)) throw new HttpError(400, '"answers" must be an array');
  return raw.map((entry: unknown): SubmittedAnswer => {
    const item = entry as { questionId?: unknown; selectedOption?: unknown } | null;
    const questionId = item?.questionId;
    const selected = item?.selectedOption;
    if (typeof questionId !== 'number' || !Number.isInteger(questionId)) {
      throw new HttpError(400, 'Each answer needs an integer "questionId"');
    }
    if (selected !== undefined && selected !== null && typeof selected !== 'string') {
      throw new HttpError(400, '"selectedOption" must be a string or null');
    }
    return { questionId, selectedOption: selected ?? null };
  });
}

type Handler = (req: AuthedRequest, res: Response) => Promise<void>;

/** Express 4 does not catch async errors, so every handler goes through here. */
const handle =
  (fn: Handler): RequestHandler =>
  (req, res) => {
    fn(req as AuthedRequest, res).catch((err: unknown) => {
      if (err instanceof HttpError) {
        res.status(err.status).json({ error: err.message });
        return;
      }
      console.error('submission.controller error:', err);
      res.status(500).json({ error: 'Internal server error' });
    });
  };

const isUniqueViolation = (err: unknown): boolean =>
  typeof err === 'object' && err !== null && (err as { code?: string }).code === '23505';

/* ------------------------------------------------------------------ */
/* POST /api/quizzes/:id/start                                         */
/* ------------------------------------------------------------------ */

const startQuiz =
  ({ pool, verifyPasscode }: SubmissionControllerDeps): Handler =>
  async (req, res) => {
    const user = requireUser(req);
    const quizId = parseId(req.params.id);
    if (quizId === null) throw new HttpError(400, 'Invalid quiz id');

    const quiz = await getQuizForExam(pool, quizId);
    if (!quiz) throw new HttpError(404, 'Quiz not found');

    // Idempotent start: an attempt already in progress is returned as-is
    // (this is what makes refresh recovery work). The passcode was already
    // verified when that attempt was created.
    const existing = await findByQuizAndUser(pool, quizId, user.userId);
    if (existing?.status === 'Graded') {
      throw new HttpError(409, 'You have already submitted this quiz');
    }
    if (existing) {
      const questions = await getQuizQuestions(pool, quizId);
      res.status(200).json(buildStartPayload(existing, quiz, questions, true));
      return;
    }

    // New attempt: the quiz must be published and currently active (UC11).
    const now = Date.now();
    const notStarted = quiz.startTime !== null && now < quiz.startTime.getTime();
    const ended = quiz.endTime !== null && now > quiz.endTime.getTime();
    if (!quiz.isPublished || notStarted || ended) {
      throw new HttpError(403, 'This quiz is not currently available');
    }

    const passcode = (req.body as { passcode?: unknown } | undefined)?.passcode;
    const allowed = await verifyPasscode(quizId, typeof passcode === 'string' ? passcode : undefined);
    if (!allowed) throw new HttpError(403, 'Incorrect passcode');

    const questions = await getQuizQuestions(pool, quizId);
    if (questions.length === 0) throw new HttpError(409, 'This quiz has no questions');

    const created = await createSubmission(pool, quizId, user.userId);
    if (created) {
      res.status(201).json(buildStartPayload(created, quiz, questions, false));
      return;
    }
    // Lost a race with a parallel start request: return the winner's submission.
    const winner = await findInProgress(pool, quizId, user.userId);
    if (!winner) throw new HttpError(409, 'You have already submitted this quiz');
    res.status(200).json(buildStartPayload(winner, quiz, questions, true));
  };

/* ------------------------------------------------------------------ */
/* POST /api/submissions/:id/submit                                    */
/* ------------------------------------------------------------------ */

const submitSubmission =
  ({ pool }: SubmissionControllerDeps): Handler =>
  async (req, res) => {
    const user = requireUser(req);
    const submissionId = parseId(req.params.id);
    if (submissionId === null) throw new HttpError(400, 'Invalid submission id');
    const answers = parseAnswers(req.body);

    const client: PoolClient = await pool.connect();
    try {
      await client.query('BEGIN');

      const submission = await findSubmissionById(client, submissionId);
      if (!submission) throw new HttpError(404, 'Submission not found');
      if (submission.userId !== user.userId) throw new HttpError(403, 'Not your submission');
      if (submission.status !== 'In Progress') {
        throw new HttpError(409, 'This submission was already submitted');
      }

      const quiz = await getQuizForExam(client, submission.quizId);
      if (!quiz) throw new HttpError(404, 'Quiz not found');
      const questions = await getQuizQuestions(client, submission.quizId);

      const knownIds = new Set(questions.map((q) => q.questionId));
      if (answers.some((a) => !knownIds.has(a.questionId))) {
        throw new HttpError(400, 'An answer refers to a question that is not in this quiz');
      }

      const graded = gradeSubmission(questions, answers);
      await saveAnswerItems(client, submissionId, graded);
      const totalScore = calculateTotal(graded);

      // Late rule: accept the answers, but flag them (FR15 / UC15).
      const submittedAt = new Date();
      const isLate = submittedAt.getTime() > deadlineOf(submission, quiz);

      const updated = await markGraded(client, submissionId, { totalScore, isLate, submittedAt });
      if (!updated) throw new HttpError(409, 'This submission was already submitted');

      await client.query('COMMIT');
      res.status(200).json({
        submissionId: updated.submissionId,
        status: updated.status,
        totalScore: updated.totalScore,
        isLate: updated.isLate,
        submittedAt: updated.submittedAt,
      });
    } catch (err) {
      try {
        await client.query('ROLLBACK');
      } catch {
        /* connection already gone: nothing more to roll back */
      }
      // A parallel duplicate request hitting the UNIQUE constraint is also a 409.
      if (isUniqueViolation(err)) throw new HttpError(409, 'This submission was already submitted');
      throw err;
    } finally {
      client.release();
    }
  };

/* ------------------------------------------------------------------ */
/* GET /api/submissions/:id  (tests and demo verification)             */
/* ------------------------------------------------------------------ */

const getSubmission =
  ({ pool }: SubmissionControllerDeps): Handler =>
  async (req, res) => {
    const user = requireUser(req);
    const submissionId = parseId(req.params.id);
    if (submissionId === null) throw new HttpError(400, 'Invalid submission id');

    const submission = await findSubmissionById(pool, submissionId);
    if (!submission) throw new HttpError(404, 'Submission not found');
    if (user.role === 'Student' && submission.userId !== user.userId) {
      throw new HttpError(403, 'Not your submission');
    }
    const answers = await getAnswerItemsBySubmission(pool, submissionId);
    res.status(200).json({ submission, answers });
  };

/* ------------------------------------------------------------------ */
/* Router: mount with app.use('/api', createSubmissionRouter({...}))   */
/* ------------------------------------------------------------------ */

export function createSubmissionRouter(deps: SubmissionControllerDeps): Router {
  const router = Router();
  const { verifyJWT, requireRole } = deps;
  router.post('/quizzes/:id/start', verifyJWT, requireRole('Student'), handle(startQuiz(deps)));
  router.post('/submissions/:id/submit', verifyJWT, requireRole('Student'), handle(submitSubmission(deps)));
  router.get(
    '/submissions/:id',
    verifyJWT,
    requireRole('Student', 'Instructor', 'Admin'),
    handle(getSubmission(deps)),
  );
  return router;
}
