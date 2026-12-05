
import { Router } from 'express';
import { QuestionController } from '../controllers/question.controller';

const router = Router();

router.get('/', QuestionController.getQuestions);
router.get('/:id', QuestionController.getQuestionById);
router.post('/', QuestionController.createQuestion);
router.put('/:id', QuestionController.updateQuestion);
router.delete('/:id', QuestionController.deleteQuestion);

export default router;
