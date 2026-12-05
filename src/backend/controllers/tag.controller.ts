
import { Request, Response } from 'express';
import { TagModel } from '../models/tag.model';
import { pool } from '../db';

export const TagController = {
  async getTags(req: Request, res: Response) {
    try {
      const tags = await TagModel.findAll();
      return res.status(200).json(tags);
    } catch (error) {
      return res.status(500).json({ message: 'Failed to retrieve tags' });
    }
  },

  async createTag(req: Request, res: Response) {
    try {
      const { name } = req.body;

      if (!name || typeof name !== 'string' || !name.trim()) {
        return res.status(400).json({ message: 'Tag name is required' });
      }

      const tag = await TagModel.create(name);
      return res.status(201).json(tag);
    } catch (error) {
      return res.status(500).json({ message: 'Failed to create tag' });
    }
  },

  async assignTags(req: Request, res: Response) {
    const questionId = Number(req.params.questionId);
    const { tag_ids } = req.body;

    if (!Number.isInteger(questionId) || questionId <= 0 ||
        !Array.isArray(tag_ids) ||
        !tag_ids.every((id: unknown) => Number.isInteger(id) && Number(id) > 0)) {
      return res.status(400).json({ message: 'Invalid question ID or tag IDs' });
    }

    const client = await pool.connect();

    try {
      await client.query('BEGIN');

      const question = await client.query(
        'SELECT question_id FROM questions WHERE question_id = $1',
        [questionId]
      );

      if (question.rowCount === 0) {
        await client.query('ROLLBACK');
        return res.status(404).json({ message: 'Question not found' });
      }

      const uniqueIds = [...new Set(tag_ids)] as number[];

      if (uniqueIds.length > 0) {
        const tags = await client.query(
          'SELECT tag_id FROM tags WHERE tag_id = ANY($1::int[])',
          [uniqueIds]
        );

        if (tags.rowCount !== uniqueIds.length) {
          await client.query('ROLLBACK');
          return res.status(400).json({ message: 'One or more tags do not exist' });
        }
      }

      await client.query(
        'DELETE FROM question_tags WHERE question_id = $1',
        [questionId]
      );

      for (const tagId of uniqueIds) {
        await client.query(
          'INSERT INTO question_tags (question_id, tag_id) VALUES ($1, $2)',
          [questionId, tagId]
        );
      }

      await client.query('COMMIT');
      return res.status(200).json({ message: 'Tags assigned successfully' });
    } catch (error) {
      await client.query('ROLLBACK');
      return res.status(500).json({ message: 'Failed to assign tags' });
    } finally {
      client.release();
    }
  }
};