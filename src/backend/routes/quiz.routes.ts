// Owner: Ahmed. Mounted at /api/quizzes. Eyad's routes (/available, /:id/schedule, /:id/passcode, /:id/verify-passcode)
// live in quizAccess.routes.ts; register those BEFORE this router so '/available' is not read as an :id.
import { Router, Request, Response, NextFunction } from 'express';
import { verifyJWT, requireRole } from '../middleware/auth'; // Eyad's middleware (adjust the path/names if different)
import { QuizController as C } from '../quiz.controller';

const wrap = (fn: (req: Request, res: Response) => Promise<unknown>) =>
  (req: Request, res: Response, next: NextFunction) => fn(req, res).catch(next);

const router = Router();
const instructor = [verifyJWT, requireRole('Instructor', 'Admin')];

router.post('/',                   ...instructor, wrap(C.create));
router.get('/mine',                ...instructor, wrap(C.listMine));
router.get('/:id',                 ...instructor, wrap(C.get));
router.put('/:id',                 ...instructor, wrap(C.update));
router.post('/:id/questions',      ...instructor, wrap(C.attach));
router.delete('/:id/questions/:qid', ...instructor, wrap(C.detach));
router.patch('/:id/publish',       ...instructor, wrap(C.publish));

export default router;
