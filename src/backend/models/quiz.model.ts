// Owner: Ahmed (FR6, FR7, FR10). Parameterized SQL only.
import { pool } from './pool'; // shared pg Pool from Eyad's skeleton (adjust the path if different)

export interface Quiz {
  id: number;
  instructor_id: number;
  title: string;
  description: string | null;
  duration_minutes: number;
  start_time: string | null;
  end_time: string | null;
  is_published: boolean;
  created_at: string;
  updated_at: string;
}

export interface QuizInput {
  title: string;
  description?: string | null;
  duration_minutes: number;
  start_time?: string | null;
  end_time?: string | null;
}

// passcode_hash is never selected, so it can never leak through the API.
const COLS = `id, instructor_id, title, description, duration_minutes,
              start_time, end_time, is_published, created_at, updated_at`;

export const QuizModel = {
  async createDraft(instructorId: number, d: QuizInput): Promise<Quiz> {
    const { rows } = await pool.query(
      `INSERT INTO quizzes (instructor_id, title, description, duration_minutes, start_time, end_time)
       VALUES ($1, $2, $3, $4, $5, $6) RETURNING ${COLS}`,
      [instructorId, d.title, d.description ?? null, d.duration_minutes, d.start_time ?? null, d.end_time ?? null]
    );
    return rows[0];
  },

  async update(id: number, d: QuizInput): Promise<Quiz | null> {
    const { rows } = await pool.query(
      `UPDATE quizzes
          SET title = $2, description = $3, duration_minutes = $4,
              start_time = $5, end_time = $6, updated_at = NOW()
        WHERE id = $1 RETURNING ${COLS}`,
      [id, d.title, d.description ?? null, d.duration_minutes, d.start_time ?? null, d.end_time ?? null]
    );
    return rows[0] ?? null;
  },

  async findById(id: number): Promise<Quiz | null> {
    const { rows } = await pool.query(`SELECT ${COLS} FROM quizzes WHERE id = $1`, [id]);
    return rows[0] ?? null;
  },

  async findByInstructor(instructorId: number, published?: boolean) {
    const { rows } = await pool.query(
      `SELECT q.id, q.title, q.duration_minutes, q.start_time, q.end_time, q.is_published,
              COUNT(qq.question_id)::int AS question_count,
              COALESCE(SUM(qs.points), 0)::int AS total_points
         FROM quizzes q
         LEFT JOIN quiz_questions qq ON qq.quiz_id = q.id
         LEFT JOIN questions qs      ON qs.id = qq.question_id
        WHERE q.instructor_id = $1
          AND ($2::boolean IS NULL OR q.is_published = $2)
        GROUP BY q.id
        ORDER BY q.created_at DESC`,
      [instructorId, published ?? null]
    );
    return rows;
  },

  async getQuestions(quizId: number) {
    const { rows } = await pool.query(
      `SELECT qs.*, qq.position
         FROM quiz_questions qq JOIN questions qs ON qs.id = qq.question_id
        WHERE qq.quiz_id = $1 ORDER BY qq.position, qs.id`,
      [quizId]
    );
    return rows;
  },

  // Returns how many were newly attached (already-attached ones are skipped).
  async attachQuestions(quizId: number, questionIds: number[]): Promise<number> {
    const { rowCount } = await pool.query(
      `INSERT INTO quiz_questions (quiz_id, question_id, position)
       SELECT $1, qid,
              (SELECT COALESCE(MAX(position), 0) FROM quiz_questions WHERE quiz_id = $1)
              + ROW_NUMBER() OVER ()
         FROM UNNEST($2::int[]) AS qid
       ON CONFLICT (quiz_id, question_id) DO NOTHING`,
      [quizId, questionIds]
    );
    return rowCount ?? 0;
  },

  async detachQuestion(quizId: number, questionId: number): Promise<boolean> {
    const { rowCount } = await pool.query(
      `DELETE FROM quiz_questions WHERE quiz_id = $1 AND question_id = $2`,
      [quizId, questionId]
    );
    return (rowCount ?? 0) > 0;
  },

  async getTotalPoints(quizId: number): Promise<number> {
    const { rows } = await pool.query(
      `SELECT COALESCE(SUM(qs.points), 0)::int AS total
         FROM quiz_questions qq JOIN questions qs ON qs.id = qq.question_id
        WHERE qq.quiz_id = $1`,
      [quizId]
    );
    return rows[0].total;
  },

  async countQuestions(quizId: number): Promise<number> {
    const { rows } = await pool.query(
      `SELECT COUNT(*)::int AS n FROM quiz_questions WHERE quiz_id = $1`, [quizId]
    );
    return rows[0].n;
  },

  async setPublished(quizId: number, published: boolean): Promise<Quiz | null> {
    const { rows } = await pool.query(
      `UPDATE quizzes SET is_published = $2, updated_at = NOW() WHERE id = $1 RETURNING ${COLS}`,
      [quizId, published]
    );
    return rows[0] ?? null;
  },
};
