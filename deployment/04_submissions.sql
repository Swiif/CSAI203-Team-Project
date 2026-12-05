-- 04_submissions.sql  (owner: Nouran)  FR11 / FR13 / FR15
-- Runs after 01_users.sql, 02_questions_tags.sql and 03_quizzes.sql because it
-- references users(user_id), quizzes(quiz_id) and questions(question_id).

CREATE TABLE IF NOT EXISTS submissions (
    submission_id  SERIAL PRIMARY KEY,
    quiz_id        INT          NOT NULL REFERENCES quizzes(quiz_id),
    user_id        INT          NOT NULL REFERENCES users(user_id),
    status         VARCHAR(20)  NOT NULL DEFAULT 'In Progress'
                   CHECK (status IN ('In Progress', 'Graded')),
    started_at     TIMESTAMPTZ  NOT NULL DEFAULT now(),
    submitted_at   TIMESTAMPTZ,
    total_score    FLOAT,
    is_late        BOOLEAN      NOT NULL DEFAULT FALSE,
    -- One attempt per student per quiz (the plan has no max_attempts column).
    CONSTRAINT uq_submissions_quiz_user UNIQUE (quiz_id, user_id)
);

CREATE TABLE IF NOT EXISTS answer_items (
    answer_item_id  SERIAL PRIMARY KEY,
    submission_id   INT    NOT NULL REFERENCES submissions(submission_id) ON DELETE CASCADE,
    question_id     INT    NOT NULL REFERENCES questions(question_id),
    selected_option TEXT,                       -- NULL = unanswered
    marks_awarded   FLOAT  NOT NULL DEFAULT 0,
    CONSTRAINT uq_answer_items_submission_question UNIQUE (submission_id, question_id)
);

-- Indexes on foreign keys (NFR1: 50 concurrent students, <= 2.0 s responses).
CREATE INDEX IF NOT EXISTS idx_submissions_quiz_id       ON submissions(quiz_id);
CREATE INDEX IF NOT EXISTS idx_submissions_user_id       ON submissions(user_id);
CREATE INDEX IF NOT EXISTS idx_answer_items_submission_id ON answer_items(submission_id);
CREATE INDEX IF NOT EXISTS idx_answer_items_question_id   ON answer_items(question_id);
