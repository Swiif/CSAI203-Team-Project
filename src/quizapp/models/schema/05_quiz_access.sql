-- Owner: Eyad (FR9 quiz passcode / access control)
-- One row per protected quiz. No row = the quiz is open (no passcode).
CREATE TABLE IF NOT EXISTS quiz_passcodes (
    quiz_id INTEGER PRIMARY KEY REFERENCES quizzes(id) ON DELETE CASCADE,
    passcode_hash TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    updated_by INTEGER REFERENCES users(id) ON DELETE SET NULL
);
