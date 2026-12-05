// Owner: Ahmed. Jest + Supertest. Needs `npm run db:setup` first.
// Demo credentials come from the README seed (Password123!). Adjust the emails to the ones Eyad seeds.
import request from 'supertest';
import app from '../../src/controllers/app';

const INSTRUCTOR = { email: process.env.TEST_INSTRUCTOR_EMAIL ?? 'instructor1@quizapp.test', password: 'Password123!' };
const STUDENT    = { email: process.env.TEST_STUDENT_EMAIL ?? 'student1@quizapp.test',       password: 'Password123!' };

async function login(c: { email: string; password: string }) {
  const r = await request(app).post('/api/auth/login').send(c);
  return `Bearer ${r.body.token}`;
}

describe('Quiz builder (FR6, FR7, FR10)', () => {
  let auth: string;
  let studentAuth: string;
  let questionIds: number[];
  let quizId: number;

  beforeAll(async () => {
    auth = await login(INSTRUCTOR);
    studentAuth = await login(STUDENT);
    const q = await request(app).get('/api/questions').set('Authorization', auth);
    questionIds = q.body.slice(0, 2).map((x: any) => x.id);
  });

  const futureWindow = () => ({
    start_time: new Date(Date.now() - 3600_000).toISOString(),
    end_time:   new Date(Date.now() + 86_400_000).toISOString(),
  });

  test('duration 0 is rejected with 400', async () => {
    const r = await request(app).post('/api/quizzes').set('Authorization', auth)
      .send({ title: 'Bad', duration_minutes: 0 });
    expect(r.status).toBe(400);
  });

  test('creates a draft quiz', async () => {
    const r = await request(app).post('/api/quizzes').set('Authorization', auth)
      .send({ title: 'Test quiz', duration_minutes: 20, ...futureWindow() });
    expect(r.status).toBe(201);
    expect(r.body.is_published).toBe(false);
    quizId = r.body.id;
  });

  test('publishing with 0 questions is rejected with 400', async () => {
    const r = await request(app).patch(`/api/quizzes/${quizId}/publish`).set('Authorization', auth).send({ published: true });
    expect(r.status).toBe(400);
  });

  test('total points update after attach and detach', async () => {
    const a = await request(app).post(`/api/quizzes/${quizId}/questions`).set('Authorization', auth).send({ questionIds });
    expect(a.status).toBe(201);
    expect(a.body.totalPoints).toBeGreaterThan(0);
    const before = a.body.totalPoints;
    const d = await request(app).delete(`/api/quizzes/${quizId}/questions/${questionIds[0]}`).set('Authorization', auth);
    expect(d.status).toBe(200);
    expect(d.body.totalPoints).toBeLessThan(before);
  });

  test('student cannot use the instructor endpoints (403)', async () => {
    const r = await request(app).get('/api/quizzes/mine').set('Authorization', studentAuth);
    expect(r.status).toBe(403);
  });

  test('unpublishing hides the quiz from /available', async () => {
    const pub = await request(app).patch(`/api/quizzes/${quizId}/publish`).set('Authorization', auth).send({ published: true });
    expect(pub.status).toBe(200);
    let list = await request(app).get('/api/quizzes/available').set('Authorization', studentAuth);
    expect(list.body.map((q: any) => q.id)).toContain(quizId);

    await request(app).patch(`/api/quizzes/${quizId}/publish`).set('Authorization', auth).send({ published: false });
    list = await request(app).get('/api/quizzes/available').set('Authorization', studentAuth);
    expect(list.body.map((q: any) => q.id)).not.toContain(quizId);
  });
});
