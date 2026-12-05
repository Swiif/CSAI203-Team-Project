import type { QueryResult, QueryResultRow } from 'pg';
import type { GradableQuestion, QuestionType } from './grading.service';

/** Anything with pg's query(): a Pool, or a PoolClient inside a transaction. */
export interface Queryable {
  query<R extends QueryResultRow = QueryResultRow>(
    text: string,
    values?: unknown[],
  ): Promise<QueryResult<R>>;
}

export type SubmissionStatus = 'In Progress' | 'Graded';

export interface Submission {
  submissionId: number;
  quizId: number;
  userId: number;
  status: SubmissionStatus;
  startedAt: Date;
  submittedAt: Date | null;
  totalScore: number | null;
  isLate: boolean;
}

const SUBMISSION_COLUMNS = `submission_id AS "submissionId", quiz_id AS "quizId",
  user_id AS "userId", status, started_at AS "startedAt",
  submitted_at AS "submittedAt", total_score AS "totalScore", is_late AS "isLate"`;

/* ------------------------------------------------------------------ */
/* Submissions (my own tables)                                         */
/* ------------------------------------------------------------------ */

/**
 * Creates an In Progress submission. Returns null when the student already has
 * a submission for this quiz (UNIQUE(quiz_id, user_id)), e.g. a double click.
 */
export async function createSubmission(
  db: Queryable,
  quizId: number,
  userId: number,
): Promise<Submission | null> {
  const result = await db.query<Submission>(
    `INSERT INTO submissions (quiz_id, user_id)
     VALUES ($1, $2)
     ON CONFLICT (quiz_id, user_id) DO NOTHING
     RETURNING ${SUBMISSION_COLUMNS}`,
    [quizId, userId],
  );
  return result.rows[0] ?? null;
}

export async function findInProgress(
  db: Queryable,
  quizId: number,
  userId: number,
): Promise<Submission | null> {
  const result = await db.query<Submission>(
    `SELECT ${SUBMISSION_COLUMNS} FROM submissions
     WHERE quiz_id = $1 AND user_id = $2 AND status = 'In Progress'`,
    [quizId, userId],
  );
  return result.rows[0] ?? null;
}

/** Any submission (In Progress or Graded) of this student for this quiz. */
export async function findByQuizAndUser(
  db: Queryable,
  quizId: number,
  userId: number,
): Promise<Submission | null> {
  const result = await db.query<Submission>(
    `SELECT ${SUBMISSION_COLUMNS} FROM submissions WHERE quiz_id = $1 AND user_id = $2`,
    [quizId, userId],
  );
  return result.rows[0] ?? null;
}

export async function findSubmissionById(
  db: Queryable,
  submissionId: number,
): Promise<Submission | null> {
  const result = await db.query<Submission>(
    `SELECT ${SUBMISSION_COLUMNS} FROM submissions WHERE submission_id = $1`,
    [submissionId],
  );
  return result.rows[0] ?? null;
}

/**
 * Saves the grading result and moves the submission to Graded.
 * The `status = 'In Progress'` condition is what blocks double submits:
 * returns null if the submission was already graded.
 */
export async function markGraded(
  db: Queryable,
  submissionId: number,
  result: { totalScore: number; isLate: boolean; submittedAt: Date },
): Promise<Submission | null> {
  const res = await db.query<Submission>(
    `UPDATE submissions
        SET status = 'Graded', total_score = $2, is_late = $3, submitted_at = $4
      WHERE submission_id = $1 AND status = 'In Progress'
      RETURNING ${SUBMISSION_COLUMNS}`,
    [submissionId, result.totalScore, result.isLate, result.submittedAt],
  );
  return res.rows[0] ?? null;
}

/* ------------------------------------------------------------------ */
/* Read-only integration points on teammates' tables                   */
/*                                                                     */
/* ASSUMED SCHEMA (documented, not invented by me beyond the SRS/Plan):*/
/*   quizzes(quiz_id, title, duration_minutes, start_time, end_time,   */
/*           is_published)                       -- Ahmed, class diagram*/
/*   quiz_questions(quiz_id, question_id)        -- Ahmed, Plan 1.3     */
/*   questions(question_id, question_text, type, points, correct_answer)*/
/*                                               -- Salma, class diagram*/
/*   question_options(option_id, question_id, option_text) -- Salma     */
/* If a name differs, change ONLY the SQL strings below.               */
/* ------------------------------------------------------------------ */

export interface QuizInfo {
  quizId: number;
  title: string;
  durationMinutes: number;
  startTime: Date | null;
  endTime: Date | null;
  isPublished: boolean;
}

export async function getQuizForExam(
  db: Queryable,
  quizId: number,
): Promise<QuizInfo | null> {
  const result = await db.query<QuizInfo>(
    `SELECT quiz_id AS "quizId", title, duration_minutes AS "durationMinutes",
            start_time AS "startTime", end_time AS "endTime",
            is_published AS "isPublished"
       FROM quizzes WHERE quiz_id = $1`,
    [quizId],
  );
  return result.rows[0] ?? null;
}

/** Question with its answer key. Internal use only: never send to students. */
export interface QuizQuestion extends GradableQuestion {
  questionText: string;
  options: string[];
}

interface QuestionRow {
  questionId: number;
  questionText: string;
  type: QuestionType;
  points: number | string;
  correctAnswer: string;
  optionText: string | null;
}

export async function getQuizQuestions(
  db: Queryable,
  quizId: number,
): Promise<QuizQuestion[]> {
  const result = await db.query<QuestionRow>(
    `SELECT q.question_id AS "questionId", q.question_text AS "questionText",
            q.type AS "type", q.points AS "points",
            q.correct_answer AS "correctAnswer", o.option_text AS "optionText"
       FROM quiz_questions qq
       JOIN questions q ON q.question_id = qq.question_id
       LEFT JOIN question_options o ON o.question_id = q.question_id
      WHERE qq.quiz_id = $1
      ORDER BY q.question_id, o.option_id`,
    [quizId],
  );

  const byId = new Map<number, QuizQuestion>();
  for (const row of result.rows) {
    let question = byId.get(row.questionId);
    if (!question) {
      question = {
        questionId: row.questionId,
        questionText: row.questionText,
        type: row.type,
        points: Number(row.points),
        correctAnswer: row.correctAnswer,
        options: [],
      };
      byId.set(row.questionId, question);
    }
    if (row.optionText !== null) question.options.push(row.optionText);
  }
  return [...byId.values()];
}
