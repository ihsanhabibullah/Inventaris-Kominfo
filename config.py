
import os
from pathlib import Path
from urllib.parse import quote_plus

from dotenv import load_dotenv


# Lokasi direktori utama proyek
BASE_DIR = Path(__file__).resolve().parent

# Membaca konfigurasi dari file .env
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

    # Membuat database URL dengan aman
    SQLALCHEMY_DATABASE_URI = (
        f"mysql+pymysql://{quote_plus(DB_USER or '')}:"
        f"{quote_plus(DB_PASSWORD)}@"
        f"{DB_HOST}:{DB_PORT}/"
        f"{DB_NAME}?charset=utf8mb4"
    )

    # SQLAlchemy settings
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
    }

    # Security settings
    WTF_CSRF_ENABLED = True
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = False  # True saat menggunakan HTTPS

    # Application settings
    DEBUG = os.getenv("FLASK_DEBUG", "False").lower() == "true"


# Validasi konfigurasi wajib
if not Config.SECRET_KEY:
    raise RuntimeError("SECRET_KEY belum diatur di file .env")

if not Config.DB_NAME or not Config.DB_USER:
    raise RuntimeError("DB_NAME dan DB_USER wajib diatur di file .env")
