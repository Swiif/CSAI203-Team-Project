# CSAI203-Team-Project
An educational platform where instructors build question banks, create timed quizzes, and view grade distributions, while students take assessments and receive instant auto graded feedback.
## Backend Setup (Authentication Module)

### Prerequisites
- Node.js (v18+)
- PostgreSQL 17 (`quizapp` database)

### Installation & Running
1. Navigate to the backend directory:
   ```bash
   cd src/backend
   npm install

   ```
2. Create a `.env` file in the project root (`CSAI203-Team-Project/.env`) based on `.env.example`:
   ```env
   PORT=5000
   DATABASE_URL=postgresql://postgres:password@localhost:5432/quizapp
   JWT_SECRET=your_jwt_secret_key
   ```
3. Start the server:
   ```bash
   npx tsx server.ts
   ```

### Authentication API Endpoints
- `POST /api/auth/register` — Register a new user (`full_name`, `email`, `password`, `role`)
- `POST /api/auth/login` — Authenticate user and return a JWT token
- `GET /api/auth/me` — Get current authenticated user profile (Requires `Authorization: Bearer <token>`)