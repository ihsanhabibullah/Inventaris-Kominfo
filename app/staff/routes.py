from flask import render_template

from app.staff import staff_bp
from app.auth.permissions import role_required


@staff_bp.route("/dashboard")
@role_required("staff")
def dashboard():
    return render_template("staff/dashboard.html")