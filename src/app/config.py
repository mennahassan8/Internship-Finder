import os
from datetime import timedelta

from dotenv import load_dotenv

load_dotenv()


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-key")
    DB_HOST = os.getenv("DB_HOST", "localhost")
    DB_PORT = int(os.getenv("DB_PORT", "3306"))
    DB_USER = os.getenv("DB_USER", "root")
    DB_PASSWORD = os.getenv("DB_PASSWORD", "")
    DB_NAME = os.getenv("DB_NAME", "icp_db")

    # A session ends after 2 hours without activity; the user must sign in again.
    PERMANENT_SESSION_LIFETIME = timedelta(hours=2)
    SESSION_COOKIE_HTTPONLY = True       # JavaScript cannot read the session cookie
    SESSION_COOKIE_SAMESITE = "Lax"      # other sites cannot send it with their forms
    CSRF_ENABLED = True                  # every POST form needs {{ csrf_token() }}
