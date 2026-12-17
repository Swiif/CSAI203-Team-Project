"""Configuration classes used by the Application Factory (create_app).

Each environment gets its own class so the app can be built for development,
testing or production without editing code:

    create_app("development")   # local work, debug on, demo accounts seeded
    create_app("testing")       # isolated throw-away database for pytest
    create_app("production")    # debug off, SECRET_KEY must come from the environment
"""
import os

SRC_DIR = os.path.abspath(os.path.dirname(__file__))
DEV_SECRET_KEY = "dev-only-secret-change-me"


def _env_flag(name: str, default: str = "false") -> bool:
    return os.environ.get(name, default).strip().lower() in ("1", "true", "yes", "on")


class Config:
    """Settings shared by every environment."""

    SECRET_KEY = os.environ.get("SECRET_KEY", DEV_SECRET_KEY)
    DATABASE_PATH = os.environ.get("DATABASE_PATH", os.path.join(SRC_DIR, "quiz_flask.db"))
    SEED_DEMO_DATA = True
    DEBUG = False
    TESTING = False

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"

    # FR25 account lockout: this many wrong passwords in a row locks the account
    MAX_FAILED_LOGINS = 5
    LOCKOUT_MINUTES = 15

    # Werkzeug's default (scrypt) is deliberately slow to resist brute force.
    PASSWORD_HASH_METHOD = "scrypt"


class DevelopmentConfig(Config):
    DEBUG = True


class TestingConfig(Config):
    TESTING = True
    SECRET_KEY = "testing-secret-key"
    # Faster hashing keeps the test suite quick; never use this outside tests.
    PASSWORD_HASH_METHOD = "pbkdf2:sha256:1000"
    # None means: create_app() makes a fresh temporary SQLite file for this app,
    # so tests never touch the development database.
    DATABASE_PATH = None


class ProductionConfig(Config):
    SEED_DEMO_DATA = _env_flag("SEED_DEMO_DATA")


config_by_name = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}
