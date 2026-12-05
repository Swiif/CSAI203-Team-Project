// Owner: Ahmed (FR6, FR7, FR10). user id and role always come from the JWT (req.user), never from the body.
import { Request, Response } from 'express';
import { QuizModel, QuizInput } from '../models/quiz.model';

type AuthedRequest = Request & { user: { id: number; role: 'Admin' | 'Instructor' | 'Student' } };

function validateDetails(b: any): { ok: true; data: QuizInput } | { ok: false; error: string } {
  const title = typeof b?.title === 'string' ? b.title.trim() : '';
  if (!title) return { ok: false, error: 'Title is required' };
  const duration = Number(b?.duration_minutes);
  if (!Number.isInteger(duration) || duration <= 0)
    return { ok: false, error: 'Duration must be a whole number greater than 0' };
  const start = b.start_time ?? null;
  const end = b.end_time ?? null;
  if (start && end && new Date(end) <= new Date(start))
    return { ok: false, error: 'End time must be after start time' };
  return { ok: true, data: { title, description: b.description ?? null, duration_minutes: duration, start_time: start, end_time: end } };
}

// Loads the quiz and checks the caller owns it. Sends the error response itself and returns null on failure.
async function loadOwned(req: Request, res: Response) {
  const { user } = req as AuthedRequest;
  const id = Number(req.params.id);
  if (!Number.isInteger(id)) { res.status(400).json({ error: 'Invalid quiz id' }); return null; }
  const quiz = await QuizModel.findById(id);
  if (!quiz) { res.status(404).json({ error: 'Quiz not found' }); return null; }
  if (quiz.instructor_id !== user.id && user.role !== 'Admin') {
    res.status(403).json({ error: 'You do not own this quiz' }); return null;
  }
  return quiz;
}

export const QuizController = {
  async create(req: Request, res: Response) {
    const v = validateDetails(req.body);
    if (!v.ok) return res.status(400).json({ error: v.error });
    const quiz = await QuizModel.createDraft((req as AuthedRequest).user.id, v.data);
    res.status(201).json(quiz);
  },

  async listMine(req: Request, res: Response) {
    const p = req.query.published;
    const filter = p === undefined ? undefined : p === 'true';
    res.json(await QuizModel.findByInstructor((req as AuthedRequest).user.id, filter));
  },

  async get(req: Request, res: Response) {
    const quiz = await loadOwned(req, res);
    if (!quiz) return;
    const [questions, totalPoints] = await Promise.all([
      QuizModel.getQuestions(quiz.id), QuizModel.getTotalPoints(quiz.id),
    ]);
    res.json({ ...quiz, questions, totalPoints });
  },

  async update(req: Request, res: Response) {
    const quiz = await loadOwned(req, res);
    if (!quiz) return;
    const v = validateDetails(req.body);
    if (!v.ok) return res.status(400).json({ error: v.error });
    res.json(await QuizModel.update(quiz.id, v.data));
  },

  async attach(req: Request, res: Response) {
    const quiz = await loadOwned(req, res);
    if (!quiz) return;
    const ids = req.body?.questionIds;
    if (!Array.isArray(ids) || ids.length === 0 || !ids.every((n: unknown) => Number.isInteger(n)))
      return res.status(400).json({ error: 'questionIds must be a non-empty array of integers' });
    try {
      const added = await QuizModel.attachQuestions(quiz.id, ids);
      res.status(201).json({ added, totalPoints: await QuizModel.getTotalPoints(quiz.id) });
    } catch (e: any) {
      if (e.code === '23503') return res.status(400).json({ error: 'One or more questions do not exist' });
      throw e;
    }
  },

  async detach(req: Request, res: Response) {
    const quiz = await loadOwned(req, res);
    if (!quiz) return;
    const removed = await QuizModel.detachQuestion(quiz.id, Number(req.params.qid));
    if (!removed) return res.status(404).json({ error: 'Question is not attached to this quiz' });
    res.json({ totalPoints: await QuizModel.getTotalPoints(quiz.id) });
  },

  async publish(req: Request, res: Response) {
    const quiz = await loadOwned(req, res);
    if (!quiz) return;
    const published = req.body?.published;
    if (typeof published !== 'boolean') return res.status(400).json({ error: 'published must be true or false' });
    if (published) {
      if ((await QuizModel.countQuestions(quiz.id)) === 0)
        return res.status(400).json({ error: 'Add at least one question before publishing' });
      if (!quiz.start_time || !quiz.end_time)
        return res.status(400).json({ error: 'Set a start and end time before publishing' });
    }
    res.json(await QuizModel.setPublished(quiz.id, published));
  },
};
