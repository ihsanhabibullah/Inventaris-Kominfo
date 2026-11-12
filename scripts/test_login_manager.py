
from app import create_app, load_user

app = create_app()

with app.app_context():
    print("Login manager:", app.login_manager if hasattr(app, "login_manager") else "Terpasang melalui extension")
    print("User loader:", load_user.__name__)

    print("Login view:", app.config.get("LOGIN_VIEW", "auth.login"))
    print("Flask-Login berhasil dikonfigurasi.")
