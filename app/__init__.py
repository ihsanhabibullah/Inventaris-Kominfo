
from flask import Flask

from config import Config
from app.extensions import db, login_manager, csrf


def create_app():
    # Membuat instance aplikasi Flask
    app = Flask(__name__)

    # Memuat konfigurasi
    app.config.from_object(Config)

    # Menginisialisasi extensions
    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)

    # Konfigurasi Flask-Login
    login_manager.login_view = "auth.login"
    login_manager.login_message = "Silakan login terlebih dahulu."
    login_manager.login_message_category = "warning"

    return app
