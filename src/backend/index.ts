
import express from 'express';
import cors from 'cors';
import dotenv from 'dotenv';

import questionRoutes from './routes/question.routes';
import tagRoutes from './routes/tag.routes';

dotenv.config();

const app = express();

app.use(cors());
app.use(express.json());

app.use('/api/questions', questionRoutes);
app.use('/api/tags', tagRoutes);

const PORT = process.env.PORT || 3000;

if (require.main === module) {
  app.listen(PORT, () => {
    console.log(`QuizApp backend running on port ${PORT}`);
  });
}

export default app;