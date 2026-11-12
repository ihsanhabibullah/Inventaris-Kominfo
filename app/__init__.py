from flask import Flask, app
from app.auth import auth_bp
from flask import render_template
from config import Config
from app.extensions import db, login_manager, csrf
from app.staff import staff_bp
from app.admin import admin_bp

@login_manager.user_loader
def load_user(user_id):
    from app.models import User

    try:
        user_id = int(user_id)
    except (TypeError, ValueError):
        return None

    return db.session.get(User, user_id)


from flask import redirect, url_for
from flask_login import current_user

@app.route("/")
def index():
    if not current_user.is_authenticated:
        return redirect(url_for("auth.login"))

    if current_user.role == "admin":
        return redirect(url_for("admin.dashboard"))

    if current_user.role == "staff":
        return redirect(url_for("staff.dashboard"))

    return redirect(url_for("auth.login"))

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

    
    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(staff_bp)

    

    @app.errorhandler(403)
    def forbidden(error):
        return render_template("errors/403.html"), 403
    
    return app
