
import { Router } from 'express';
import { TagController } from '../controllers/tag.controller';

const router = Router();

router.get('/', TagController.getTags);
router.post('/', TagController.createTag);
router.put('/question/:questionId', TagController.assignTags);

export default router;