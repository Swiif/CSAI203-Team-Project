
import { pool } from '../db';

export const TagModel = {
  async findAll() {
    const result = await pool.query(
      `SELECT tag_id, name
       FROM tags
       ORDER BY name ASC`
    );

    return result.rows;
  },

  async findByName(name: string) {
    const result = await pool.query(
      `SELECT tag_id, name
       FROM tags
       WHERE LOWER(name) = LOWER($1)`,
      [name.trim()]
    );

    return result.rows[0] || null;
  },

  async create(name: string) {
    const cleanName = name.trim();

    if (!cleanName) {
      throw new Error('Tag name is required');
    }

    const result = await pool.query(
      `INSERT INTO tags (name)
       VALUES ($1)
       ON CONFLICT (name)
       DO UPDATE SET name = EXCLUDED.name
       RETURNING tag_id, name`,
      [cleanName]
    );

    return result.rows[0];
  }
};