from flask import render_template

from app.admin import admin_bp
from app.auth.permissions import role_required


@admin_bp.route("/dashboard")
@role_required("admin")
def dashboard():
    return render_template("admin/dashboard.html")