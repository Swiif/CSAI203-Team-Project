import { Request, Response } from 'express';
import { QuestionModel } from '../models/question.model';

export const QuestionController = {
  // Get all questions or search using filters
  async getQuestions(req: Request, res: Response) {
    try {
      const questions = await QuestionModel.search({
        keyword: req.query.keyword as string,
        question_type: req.query.question_type as string,
        instructor_id: req.query.instructor_id
          ? Number(req.query.instructor_id)
          : undefined,
        tag_id: req.query.tag_id
          ? Number(req.query.tag_id)
          : undefined
      });

      return res.status(200).json(questions);
    } catch (error) {
      console.error(error);
      return res.status(500).json({
        message: 'Failed to retrieve questions',
        error: String(error)
      });
    }
  },

  // Get one question
  async getQuestionById(req: Request, res: Response) {
    try {
      const question = await QuestionModel.findById(
        Number(req.params.id)
      );

      if (!question) {
        return res.status(404).json({
          message: 'Question not found'
        });
      }

      return res.status(200).json(question);
    } catch (error) {
      console.error(error);
      return res.status(500).json({
        message: 'Failed to retrieve question'
      });
    }
  },

   // Create a question
  async createQuestion(req: Request, res: Response) {
    try {
      const { question_text, question_type, points, options } = req.body;

      if (!question_text || !String(question_text).trim()) {
        return res.status(400).json({ message: 'Question text is required' });
      }

      if (!['mcq', 'true_false'].includes(question_type)) {
        return res.status(400).json({
          message: 'Question type must be mcq or true_false'
        });
      }

      if (points === undefined || Number(points) <= 0) {
        return res.status(400).json({
          message: 'Points must be greater than 0'
        });
      }

      if (!Array.isArray(options) || options.length < 2) {
        return res.status(400).json({
          message: 'At least 2 options are required'
        });
      }

      const correctCount = options.filter(
        (o: any) => o.is_correct === true
      ).length;

      if (correctCount !== 1) {
        return res.status(400).json({
          message: 'Exactly one option must be marked as correct'
        });
      }

      const question = await QuestionModel.create(req.body);

      return res.status(201).json({
        message: 'Question created successfully',
        question
      });
    } catch (error) {
      console.error(error);
      return res.status(400).json({
        message: 'Failed to create question'
      });
    }
  },

  // Update a question
  async updateQuestion(req: Request, res: Response) {
    try {
      const question = await QuestionModel.update(
        Number(req.params.id),
        req.body
      );

      if (!question) {
        return res.status(404).json({
          message: 'Question not found'
        });
      }

      return res.status(200).json({
        message: 'Question updated successfully',
        question
      });
    } catch (error) {
      console.error(error);
      return res.status(400).json({
        message: 'Failed to update question'
      });
    }
  },

  // Delete a question
  async deleteQuestion(req: Request, res: Response) {
    try {
      const result = await QuestionModel.delete(
        Number(req.params.id)
      );

      if (!result.deleted) {
        return res.status(409).json({
          message: result.reason
        });
      }

      return res.status(200).json({
        message: 'Question deleted successfully'
      });
    } catch (error) {
      console.error(error);
      return res.status(500).json({
        message: 'Failed to delete question'
      });
    }
  }
};