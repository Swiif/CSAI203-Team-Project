import { pool } from '../db';

export interface QuestionOption {
  option_text: string;
  is_correct: boolean;
}

export interface CreateQuestionData {
  instructor_id: number;
  question_text: string;
  question_type: 'mcq' | 'true_false' | 'short_answer';
  points: number;
  options: QuestionOption[];
}

export const QuestionModel = {
  // Create a question with its options
  async create(data: CreateQuestionData) {
    const client = await pool.connect();

    try {
      await client.query('BEGIN');

      const questionResult = await client.query(
        `INSERT INTO questions
         (instructor_id, question_text, question_type, points)
         VALUES ($1, $2, $3, $4)
         RETURNING *`,
        [
          data.instructor_id,
          data.question_text,
          data.question_type,
          data.points
        ]
      );

      const question = questionResult.rows[0];

      for (const option of data.options || []) {
        await client.query(
          `INSERT INTO question_options
           (question_id, option_text, is_correct)
           VALUES ($1, $2, $3)`,
          [question.question_id, option.option_text, option.is_correct]
        );
      }

      await client.query('COMMIT');
      return question;

    } catch (error) {
      await client.query('ROLLBACK');
      throw error;
    } finally {
      client.release();
    }
  },

  // Find a question by ID
  async findById(questionId: number) {
    const result = await pool.query(
      `SELECT q.*,
        COALESCE(
          (SELECT json_agg(json_build_object('tag_id', t.tag_id, 'name', t.name))
           FROM question_tags qt
           JOIN tags t ON t.tag_id = qt.tag_id
           WHERE qt.question_id = q.question_id),
          '[]'
        ) AS tags,
        COALESCE(
          json_agg(
            json_build_object(
              'option_id', o.option_id,
              'option_text', o.option_text,
              'is_correct', o.is_correct
            )
          ) FILTER (WHERE o.option_id IS NOT NULL),
          '[]'
        ) AS options
       FROM questions q
       LEFT JOIN question_options o
         ON q.question_id = o.question_id
       WHERE q.question_id = $1
       GROUP BY q.question_id`,
      [questionId]
    );

    return result.rows[0] || null;
  },

  // Search and filter questions
  async search(filters: {
    keyword?: string;
    question_type?: string;
    instructor_id?: number;
    tag_id?: number;
  }) {
    const conditions: string[] = [];
    const values: any[] = [];

    if (filters.keyword) {
      values.push(`%${filters.keyword}%`);
      conditions.push(`q.question_text ILIKE $${values.length}`);
    }

    if (filters.question_type) {
      values.push(filters.question_type);
      conditions.push(`q.question_type = $${values.length}`);
    }

    if (filters.instructor_id) {
      values.push(filters.instructor_id);
      conditions.push(`q.instructor_id = $${values.length}`);
    }

    if (filters.tag_id) {
      values.push(filters.tag_id);
      conditions.push(
        `EXISTS (
          SELECT 1 FROM question_tags qt
          WHERE qt.question_id = q.question_id
          AND qt.tag_id = $${values.length}
        )`
      );
    }

    const whereClause = conditions.length
      ? `WHERE ${conditions.join(' AND ')}`
      : '';

    const result = await pool.query(
      `SELECT q.*,
        COALESCE(
          (SELECT json_agg(json_build_object('tag_id', t.tag_id, 'name', t.name))
           FROM question_tags qt
           JOIN tags t ON t.tag_id = qt.tag_id
           WHERE qt.question_id = q.question_id),
          '[]'
        ) AS tags,
        COALESCE(
          json_agg(
            json_build_object(
              'option_id', o.option_id,
              'option_text', o.option_text,
              'is_correct', o.is_correct
            )
          ) FILTER (WHERE o.option_id IS NOT NULL),
          '[]'
        ) AS options
       FROM questions q
       LEFT JOIN question_options o
         ON q.question_id = o.question_id
       ${whereClause}
       GROUP BY q.question_id
       ORDER BY q.created_at DESC`,
      values
    );

    return result.rows;
  },

  // Update a question and its options
  async update(
    questionId: number,
    data: Partial<CreateQuestionData>
  ) {
    const client = await pool.connect();

    try {
      await client.query('BEGIN');

      const fields: string[] = [];
      const values: any[] = [];

      if (data.question_text !== undefined) {
        values.push(data.question_text);
        fields.push(`question_text = $${values.length}`);
      }

      if (data.question_type !== undefined) {
        values.push(data.question_type);
        fields.push(`question_type = $${values.length}`);
      }

      if (data.points !== undefined) {
        values.push(data.points);
        fields.push(`points = $${values.length}`);
      }

      if (fields.length > 0) {
        values.push(questionId);

        const result = await client.query(
          `UPDATE questions
           SET ${fields.join(', ')}
           WHERE question_id = $${values.length}
           RETURNING *`,
          values
        );

        if (result.rowCount === 0) {
          await client.query('ROLLBACK');
          return null;
        }
      } else {
        const result = await client.query(
          'SELECT * FROM questions WHERE question_id = $1',
          [questionId]
        );

        if (result.rowCount === 0) {
          await client.query('ROLLBACK');
          return null;
        }
      }

      if (data.options !== undefined) {
        await client.query(
          'DELETE FROM question_options WHERE question_id = $1',
          [questionId]
        );

        for (const option of data.options) {
          await client.query(
            `INSERT INTO question_options
             (question_id, option_text, is_correct)
             VALUES ($1, $2, $3)`,
            [questionId, option.option_text, option.is_correct]
          );
        }
      }

      await client.query('COMMIT');

      return await this.findById(questionId);

    } catch (error) {
      await client.query('ROLLBACK');
      throw error;
    } finally {
      client.release();
    }
  },

  // Delete a question if it is not used in a quiz
  async delete(questionId: number) {
    const client = await pool.connect();

    try {
      await client.query('BEGIN');

      const existing = await client.query(
        'SELECT question_id FROM questions WHERE question_id = $1',
        [questionId]
      );

      if (existing.rowCount === 0) {
        await client.query('ROLLBACK');
        return { deleted: false, reason: 'Question not found' };
      }

      const used = await client.query(
        'SELECT quiz_id FROM quiz_questions WHERE question_id = $1',
        [questionId]
      );

      if (used.rowCount && used.rowCount > 0) {
        await client.query('ROLLBACK');
        return {
          deleted: false,
          reason: 'Question is already used in a quiz'
        };
      }

      await client.query(
        'DELETE FROM questions WHERE question_id = $1',
        [questionId]
      );

      await client.query('COMMIT');

      return { deleted: true };

    } catch (error) {
      await client.query('ROLLBACK');
      throw error;
    } finally {
      client.release();
    }
  }
};