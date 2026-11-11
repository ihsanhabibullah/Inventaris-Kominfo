
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from flask_wtf.csrf import CSRFProtect


# Database ORM
db = SQLAlchemy()

# Authentication manager
login_manager = LoginManager()

# CSRF protection
csrf = CSRFProtect()
