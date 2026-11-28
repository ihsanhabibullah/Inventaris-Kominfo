
from flask import Flask, render_template, redirect, url_for, abort
from flask_login import current_user

from config import Config
from app.extensions import db, login_manager, csrf

from app.auth import auth_bp
from app.admin import admin_bp
from app.staff import staff_bp


@login_manager.user_loader
def load_user(user_id):
    from app.models import User

    try:
        user_id = int(user_id)
    except (TypeError, ValueError):
        return None

    user = db.session.get(User, user_id)

    # Akun yang dinonaktifkan tidak boleh mempertahankan sesi login.
    if user is None or not user.is_active:
        return None

    return user


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    # Inisialisasi ekstensi
    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)

    # Konfigurasi Flask-Login
    login_manager.login_view = "auth.login"
    login_manager.login_message = "Silakan login terlebih dahulu."
    login_manager.login_message_category = "warning"

    # Registrasi blueprint
    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(staff_bp)

    # Root route
    @app.route("/")
    def index():
        if not current_user.is_authenticated:
            return redirect(url_for("auth.login"))

        if not current_user.is_active:
            abort(403)

        if current_user.role == "admin":
            return redirect(url_for("admin.dashboard"))

        if current_user.role == "staff":
            return redirect(url_for("staff.dashboard"))

        abort(403)

    # Error handler 403
    @app.errorhandler(403)
    def forbidden(error):
        return render_template("errors/403.html"), 403

    return app
