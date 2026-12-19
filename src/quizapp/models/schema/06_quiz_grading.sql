CREATE TABLE IF NOT EXISTS quiz_grading (
    quiz_id INTEGER PRIMARY KEY REFERENCES quizzes(id) ON DELETE CASCADE,
    policy TEXT NOT NULL DEFAULT 'standard'
        CHECK (policy IN ('standard', 'negative'))
);
