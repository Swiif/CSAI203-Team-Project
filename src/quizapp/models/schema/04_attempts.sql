-- 04_attempts.sql  (owner: Nouran)  FR11 / FR13 / FR14 / FR15
-- Loaded after 01_users, 02_questions and 03_quizzes (it references users and quizzes).
-- answers_json: {"<question_id>": "<chosen option text>"}
-- marks_json:   {"<question_id>": <marks awarded>}  (auto-graded, then adjustable by FR14)

CREATE TABLE IF NOT EXISTS attempts (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    quiz_id         INTEGER NOT NULL REFERENCES quizzes(id),
    student_id      INTEGER NOT NULL REFERENCES users(id),
    started_at      TEXT    NOT NULL,
    submitted_at    TEXT,
    is_submitted    INTEGER NOT NULL DEFAULT 0 CHECK (is_submitted IN (0, 1)),
    is_late         INTEGER NOT NULL DEFAULT 0 CHECK (is_late IN (0, 1)),
    auto_submitted  INTEGER NOT NULL DEFAULT 0 CHECK (auto_submitted IN (0, 1)),
    answers_json    TEXT    NOT NULL DEFAULT '{}',
    marks_json      TEXT    NOT NULL DEFAULT '{}',
    score           NUMERIC,
    max_score       NUMERIC,
    UNIQUE (quiz_id, student_id)
);

CREATE INDEX IF NOT EXISTS idx_attempts_quiz_id    ON attempts(quiz_id);
CREATE INDEX IF NOT EXISTS idx_attempts_student_id ON attempts(student_id);
