from flask import Blueprint

auth_bp = Blueprint(
    "auth",
    __name__,
    url_prefix="/auth"
)



from app.auth import routes
from app.auth import auth_bp