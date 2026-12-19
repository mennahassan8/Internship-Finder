import os
import tempfile
from datetime import timedelta

from dotenv import load_dotenv

load_dotenv()

DEV_SECRET_KEY = "dev-secret-key"


class Config:
    DEBUG = False
    TESTING = False
    SECRET_KEY = os.getenv("SECRET_KEY", DEV_SECRET_KEY)
    DB_HOST = os.getenv("DB_HOST", "localhost")
    DB_PORT = int(os.getenv("DB_PORT", "3306"))
    DB_USER = os.getenv("DB_USER", "root")
    DB_PASSWORD = os.getenv("DB_PASSWORD", "")
    DB_NAME = os.getenv("DB_NAME", "icp_db")

    PERMANENT_SESSION_LIFETIME = timedelta(hours=2)
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = False
    CSRF_ENABLED = True

    UPLOAD_FOLDER = os.getenv(
        "UPLOAD_FOLDER",
        os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "uploads")),
    )
    MAX_CV_BYTES = 5 * 1024 * 1024
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024

    @classmethod
    def validate(cls):
        return None


class DevelopmentConfig(Config):
    DEBUG = True


class TestingConfig(Config):
    TESTING = True
    SECRET_KEY = "test-secret-key"
    CSRF_ENABLED = False
    DB_NAME = os.getenv("TEST_DB_NAME", "icp_test_db")
    UPLOAD_FOLDER = os.path.join(tempfile.gettempdir(), "icp_test_uploads")

    @classmethod
    def validate(cls):
        if "test" not in cls.DB_NAME.lower():
            raise RuntimeError(
                f"Testing config refuses database '{cls.DB_NAME}': "
                "the test database name must contain 'test'."
            )
        if cls.DB_NAME == Config.DB_NAME:
            raise RuntimeError("The test database must be different from the main database.")


class ProductionConfig(Config):
    SESSION_COOKIE_SECURE = os.getenv("SESSION_COOKIE_SECURE", "false").lower() == "true"

    @classmethod
    def validate(cls):
        if not cls.SECRET_KEY or cls.SECRET_KEY == DEV_SECRET_KEY:
            raise RuntimeError("Production needs a real SECRET_KEY environment variable.")


CONFIGS = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}
DEFAULT_CONFIG = "development"


def get_config(config_name=None):
    name = (config_name or os.getenv("APP_CONFIG") or DEFAULT_CONFIG).strip().lower()
    if name not in CONFIGS:
        raise ValueError(
            f"Unknown config '{name}'. Use one of: {', '.join(sorted(CONFIGS))}."
        )
    return CONFIGS[name]
