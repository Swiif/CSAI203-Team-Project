-- Owner: Ahmed (FR6, FR7, FR10). Run after 01_users.sql and 02_questions_tags.sql.
-- Eyad's 05_quiz_access.sql adds the schedule CHECK and passcode constraints on top of this table.

CREATE TABLE IF NOT EXISTS quizzes (
    id               SERIAL PRIMARY KEY,
    instructor_id    INTEGER      NOT NULL REFERENCES users(id),
    title            VARCHAR(255) NOT NULL,
    description      TEXT,
    duration_minutes INTEGER      NOT NULL CHECK (duration_minutes > 0),
    start_time       TIMESTAMPTZ,
    end_time         TIMESTAMPTZ,
    passcode_hash    VARCHAR(255),
    is_published     BOOLEAN      NOT NULL DEFAULT FALSE,
    created_at       TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at       TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS quiz_questions (
    quiz_id     INTEGER NOT NULL REFERENCES quizzes(id)   ON DELETE CASCADE,
    question_id INTEGER NOT NULL REFERENCES questions(id) ON DELETE RESTRICT,
    position    INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (quiz_id, question_id)
);

CREATE INDEX IF NOT EXISTS idx_quizzes_instructor      ON quizzes(instructor_id);
CREATE INDEX IF NOT EXISTS idx_quiz_questions_question ON quiz_questions(question_id);
