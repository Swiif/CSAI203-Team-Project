-- Owner: Eyad (authentication, accounts, admin user management, account lockout)
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    email TEXT UNIQUE,
    full_name TEXT NOT NULL DEFAULT '',
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'student' CHECK (role IN ('admin', 'instructor', 'student')),
    token TEXT UNIQUE,
    is_active INTEGER NOT NULL DEFAULT 1,              -- FR21: admin can disable an account
    failed_login_attempts INTEGER NOT NULL DEFAULT 0,  -- FR25: consecutive wrong passwords
    locked_until TEXT,                                 -- FR25: ISO time the lock ends
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
