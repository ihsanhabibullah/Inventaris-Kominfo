
import os
from pathlib import Path
from urllib.parse import quote_plus

from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent

load_dotenv(BASE_DIR / ".env")


class Config:
    # Flask security
    SECRET_KEY = os.getenv("SECRET_KEY")

    # Database configuration
    DB_HOST = os.getenv("DB_HOST", "localhost")
    DB_PORT = os.getenv("DB_PORT", "3306")
    DB_NAME = os.getenv("DB_NAME")
    DB_USER = os.getenv("DB_USER")
    DB_PASSWORD = os.getenv("DB_PASSWORD", "")

    # Database URI
    SQLALCHEMY_DATABASE_URI = (
        f"mysql+pymysql://{quote_plus(DB_USER or '')}:"
        f"{quote_plus(DB_PASSWORD)}@"
        f"{DB_HOST}:{DB_PORT}/"
        f"{quote_plus(DB_NAME or '')}?charset=utf8mb4"
    )

    # SQLAlchemy
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
    }

    # CSRF protection
    WTF_CSRF_ENABLED = True

    # Session security
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = (
        os.getenv("SESSION_COOKIE_SECURE", "False").lower() == "true"
    )

    # Application settings
    DEBUG = os.getenv("FLASK_DEBUG", "False").lower() == "true"


# Required configuration validation
if not Config.SECRET_KEY or len(Config.SECRET_KEY) < 32:
    raise RuntimeError(
        "SECRET_KEY wajib diatur dan minimal 32 karakter."
    )

if not all([
    Config.DB_HOST,
    Config.DB_PORT,
    Config.DB_NAME,
    Config.DB_USER,
]):
    raise RuntimeError(
        "DB_HOST, DB_PORT, DB_NAME, dan DB_USER wajib diatur di .env."
    )


