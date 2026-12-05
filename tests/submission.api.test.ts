import express from 'express';
import type { RequestHandler } from 'express';
import request from 'supertest';
import { newDb } from 'pg-mem';
import { readFileSync } from 'fs';
import { join } from 'path';
import type { Pool } from 'pg';
import { createSubmissionRouter } from '../../src/controllers/submission.controller';
import type { AuthUser } from '../../src/controllers/submission.controller';

/*
 * Test doubles for teammates' work (documented interface):
 *  - verifyJWT/requireRole (Eyad): the test sends "x-test-user: <id>:<role>".
 *  - verifyPasscode (Eyad): the correct passcode is "secret".
 *  - users / quizzes / questions / question_options / quiz_questions
 *    (Eyad, Ahmed, Salma): minimal stand-in tables with the assumed columns.
 * My own tables come from the REAL src/models/db/04_submissions.sql.
 */
const fakeVerifyJWT: RequestHandler = (req, res, next) => {
  const header = req.header('x-test-user');
  if (!header) {
    res.status(401).json({ error: 'No token' });
    return;
  }
  const [id, role] = header.split(':');
  (req as express.Request & { user?: AuthUser }).user = {
    userId: Number(id),
    role: role as AuthUser['role'],
  };
  next();
};
const fakeRequireRole =
  (...roles: AuthUser['role'][]): RequestHandler =>
  (req, res, next) => {
    const user = (req as express.Request & { user?: AuthUser }).user;
    if (!user || !roles.includes(user.role)) {
      res.status(403).json({ error: 'Forbidden' });
      return;
    }
    next();
  };

const STUDENT = 'x-test-user';
const student = (id: number) => `${id}:Student`;

async function buildApp() {
  const db = newDb();
  db.public.none(`
    CREATE TABLE users (user_id SERIAL PRIMARY KEY, email VARCHAR(100));
    CREATE TABLE quizzes (quiz_id SERIAL PRIMARY KEY, title TEXT, duration_minutes INT,
      start_time TIMESTAMPTZ, end_time TIMESTAMPTZ, is_published BOOLEAN);
    CREATE TABLE questions (question_id SERIAL PRIMARY KEY, question_text TEXT, type VARCHAR(10),
      points FLOAT, correct_answer TEXT);
    CREATE TABLE question_options (option_id SERIAL PRIMARY KEY, question_id INT, option_text TEXT);
    CREATE TABLE quiz_questions (quiz_id INT, question_id INT);
    INSERT INTO users (email) VALUES ('s1@x.com'), ('s2@x.com');
    INSERT INTO quizzes (title, duration_minutes, is_published) VALUES ('Demo Quiz', 30, true);
    INSERT INTO questions (question_text, type, points, correct_answer) VALUES
      ('Capital of France?', 'MCQ', 2, 'Paris'),
      ('The sky is blue.', 'TF', 3, 'True'),
      ('2 + 2 = ?', 'MCQ', 5, '4');
    INSERT INTO question_options (question_id, option_text) VALUES
      (1, 'Paris'), (1, 'Rome'), (1, 'Madrid'), (3, '3'), (3, '4'), (3, '5');
    INSERT INTO quiz_questions VALUES (1, 1), (1, 2), (1, 3);
  `);
  db.public.none(readFileSync(join(__dirname, '../../src/models/db/04_submissions.sql'), 'utf8'));

  const { Pool: PgMemPool } = db.adapters.createPg();
  const pool = new PgMemPool() as unknown as Pool;
  const app = express();
  app.use(express.json());
  app.use(
    '/api',
    createSubmissionRouter({
      pool,
      verifyJWT: fakeVerifyJWT,
      requireRole: fakeRequireRole,
      verifyPasscode: async (_quizId, passcode) => passcode === 'secret',
    }),
  );
  return { app, db };
}

const CORRECT = [
  { questionId: 1, selectedOption: 'Paris' },
  { questionId: 2, selectedOption: 'True' },
  { questionId: 3, selectedOption: '4' },
];
const WRONG = [
  { questionId: 1, selectedOption: 'Rome' },
  { questionId: 2, selectedOption: 'False' },
  { questionId: 3, selectedOption: '5' },
];

describe('Submission API', () => {
  let app: express.Express;
  let db: ReturnType<typeof newDb>;

  beforeEach(async () => {
    ({ app, db } = await buildApp());
  });

  const start = (userId = 1, passcode = 'secret') =>
    request(app).post('/api/quizzes/1/start').set(STUDENT, student(userId)).send({ passcode });
  const submit = (id: number, answers: unknown, userId = 1) =>
    request(app).post(`/api/submissions/${id}/submit`).set(STUDENT, student(userId)).send({ answers });

  it('start: creates a submission and returns questions with server remaining time', async () => {
    const res = await start();
    expect(res.status).toBe(201);
    expect(res.body.questions).toHaveLength(3);
    expect(res.body.quiz.totalPoints).toBe(10);
    expect(res.body.remainingSeconds).toBeGreaterThan(1790);
    expect(res.body.remainingSeconds).toBeLessThanOrEqual(1800);
  });

  it('start: never exposes correct answers', async () => {
    const res = await start();
    const text = JSON.stringify(res.body).toLowerCase();
    expect(text).not.toContain('correctanswer');
    expect(text).not.toContain('correct_answer');
    for (const q of res.body.questions) expect(Object.keys(q)).not.toContain('correctAnswer');
  });

  it('start: TF question without stored options gets True/False', async () => {
    const res = await start();
    const tf = res.body.questions.find((q: { questionId: number }) => q.questionId === 2);
    expect(tf.options).toEqual(['True', 'False']);
  });

  it('start twice returns the existing in-progress submission', async () => {
    const first = await start();
    const second = await start();
    expect(second.status).toBe(200);
    expect(second.body.resumed).toBe(true);
    expect(second.body.submission.submissionId).toBe(first.body.submission.submissionId);
    const rows = db.public.many('SELECT * FROM submissions');
    expect(rows).toHaveLength(1);
  });

  it('start: wrong passcode returns 403 and creates nothing', async () => {
    const res = await start(1, 'nope');
    expect(res.status).toBe(403);
    expect(db.public.many('SELECT * FROM submissions')).toHaveLength(0);
  });

  it('start: requires a token (401) and the Student role (403)', async () => {
    expect((await request(app).post('/api/quizzes/1/start')).status).toBe(401);
    const res = await request(app).post('/api/quizzes/1/start').set(STUDENT, '9:Instructor');
    expect(res.status).toBe(403);
  });

  it('start: unpublished quiz is not available (403)', async () => {
    db.public.none('UPDATE quizzes SET is_published = false');
    expect((await start()).status).toBe(403);
  });

  it('submit: all correct gives the full total and Graded status', async () => {
    const id = (await start()).body.submission.submissionId;
    const res = await submit(id, CORRECT);
    expect(res.status).toBe(200);
    expect(res.body.totalScore).toBe(10);
    expect(res.body.status).toBe('Graded');
    expect(res.body.isLate).toBe(false);
  });

  it('submit: all incorrect gives 0', async () => {
    const id = (await start()).body.submission.submissionId;
    const res = await submit(id, WRONG);
    expect(res.status).toBe(200);
    expect(res.body.totalScore).toBe(0);
  });

  it('submit: unanswered questions receive zero and are stored as null', async () => {
    const id = (await start()).body.submission.submissionId;
    const res = await submit(id, [{ questionId: 1, selectedOption: 'Paris' }]);
    expect(res.body.totalScore).toBe(2);
    const items = db.public.many('SELECT * FROM answer_items ORDER BY question_id');
    expect(items).toHaveLength(3);
    expect(items[1].selected_option).toBeNull();
    expect(items[1].marks_awarded).toBe(0);
  });

  it('submit: duplicate submission returns 409 and keeps the first result', async () => {
    const id = (await start()).body.submission.submissionId;
    expect((await submit(id, CORRECT)).status).toBe(200);
    expect((await submit(id, WRONG)).status).toBe(409);
    const got = await request(app).get(`/api/submissions/${id}`).set(STUDENT, student(1));
    expect(got.body.submission.totalScore).toBe(10);
  });

  it('submit: starting again after submitting returns 409', async () => {
    const id = (await start()).body.submission.submissionId;
    await submit(id, CORRECT);
    expect((await start()).status).toBe(409);
  });

  it('submit: late submission sets is_late = true but is still graded', async () => {
    const id = (await start()).body.submission.submissionId;
    db.public.none(
      `UPDATE submissions SET started_at = now() - interval '2 hours' WHERE submission_id = ${id}`,
    );
    const res = await submit(id, CORRECT);
    expect(res.status).toBe(200);
    expect(res.body.isLate).toBe(true);
    expect(res.body.totalScore).toBe(10);
  });

  it('start after the deadline reports 0 remaining seconds (server clock)', async () => {
    const id = (await start()).body.submission.submissionId;
    db.public.none(
      `UPDATE submissions SET started_at = now() - interval '2 hours' WHERE submission_id = ${id}`,
    );
    const res = await start();
    expect(res.body.remainingSeconds).toBe(0);
  });

  it('submit: another student cannot submit my attempt (403)', async () => {
    const id = (await start()).body.submission.submissionId;
    expect((await submit(id, CORRECT, 2)).status).toBe(403);
  });

  it('submit: unknown question id returns 400 and nothing is saved', async () => {
    const id = (await start()).body.submission.submissionId;
    const res = await submit(id, [{ questionId: 999, selectedOption: 'x' }]);
    expect(res.status).toBe(400);
    expect(db.public.many('SELECT * FROM answer_items')).toHaveLength(0);
    expect(db.public.many('SELECT * FROM submissions')[0].status).toBe('In Progress');
  });

  it('submit: malformed body returns 400; unknown submission returns 404', async () => {
    const id = (await start()).body.submission.submissionId;
    expect((await submit(id, 'oops')).status).toBe(400);
    expect((await submit(9999, CORRECT)).status).toBe(404);
  });

  it('GET: owner can read; other student gets 403; instructor can read', async () => {
    const id = (await start()).body.submission.submissionId;
    await submit(id, CORRECT);
    const own = await request(app).get(`/api/submissions/${id}`).set(STUDENT, student(1));
    expect(own.status).toBe(200);
    expect(own.body.answers).toHaveLength(3);
    expect((await request(app).get(`/api/submissions/${id}`).set(STUDENT, student(2))).status).toBe(403);
    expect((await request(app).get(`/api/submissions/${id}`).set(STUDENT, '7:Instructor')).status).toBe(200);
  });
});
