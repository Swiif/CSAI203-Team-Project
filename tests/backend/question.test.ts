import request from 'supertest';
import app from '../../src/backend/index';
import { pool } from '../../src/backend/db';

const mcq = (text: string, withCorrect = true) => ({
  instructor_id: 1,
  question_text: text,
  question_type: 'mcq',
  points: 1,
  options: [
    { option_text: 'A', is_correct: withCorrect },
    { option_text: 'B', is_correct: false }
  ]
});

afterAll(async () => {
  await pool.query(`DELETE FROM quizzes WHERE title LIKE 'TEST_%'`);
  await pool.query(`DELETE FROM questions WHERE question_text LIKE 'TEST_%'`);
  await pool.query(`DELETE FROM tags WHERE name LIKE 'TEST_%'`);
  await pool.end();
});

describe('Question bank (FR2, FR3, FR4)', () => {
  test('MCQ without a correct answer returns 400', async () => {
    const res = await request(app)
      .post('/api/questions')
      .send(mcq('TEST_no_correct', false));

    expect(res.status).toBe(400);
  });

  test('deleting a question used in a quiz returns 409', async () => {
    const created = await request(app)
      .post('/api/questions')
      .send(mcq('TEST_used_in_quiz'));
    expect(created.status).toBe(201);
    const questionId = created.body.question.question_id;

    const quiz = await pool.query(
      `INSERT INTO quizzes (instructor_id, title) VALUES (1, 'TEST_quiz') RETURNING quiz_id`
    );
    await pool.query(
      `INSERT INTO quiz_questions (quiz_id, question_id) VALUES ($1, $2)`,
      [quiz.rows[0].quiz_id, questionId]
    );

    const res = await request(app).delete(`/api/questions/${questionId}`);
    expect(res.status).toBe(409);
  });

  test('search by keyword and by tag', async () => {
    const created = await request(app)
      .post('/api/questions')
      .send(mcq('TEST_search_banana'));
    const questionId = created.body.question.question_id;

    const tag = await request(app)
      .post('/api/tags')
      .send({ name: 'TEST_search_tag' });
    const tagId = tag.body.tag_id;

    await request(app)
      .put(`/api/tags/question/${questionId}`)
      .send({ tag_ids: [tagId] });

    const byKeyword = await request(app).get('/api/questions?keyword=TEST_search_banana');
    expect(byKeyword.status).toBe(200);
    expect(byKeyword.body.length).toBe(1);

    const byTag = await request(app).get(`/api/questions?tag_id=${tagId}`);
    expect(byTag.body.some((q: any) => q.question_id === questionId)).toBe(true);

    const noMatch = await request(app).get('/api/questions?tag_id=999999');
    expect(noMatch.body).toEqual([]);
  });

  test('tags are saved with the question', async () => {
    const created = await request(app)
      .post('/api/questions')
      .send(mcq('TEST_tags_saved'));
    const questionId = created.body.question.question_id;

    const tag = await request(app)
      .post('/api/tags')
      .send({ name: 'TEST_saved_tag' });

    const assign = await request(app)
      .put(`/api/tags/question/${questionId}`)
      .send({ tag_ids: [tag.body.tag_id] });
    expect(assign.status).toBe(200);

    const res = await request(app).get(`/api/questions/${questionId}`);
    expect(res.body.tags.map((t: any) => t.name)).toContain('TEST_saved_tag');
  });
});