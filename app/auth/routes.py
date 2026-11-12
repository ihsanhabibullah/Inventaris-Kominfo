from flask import render_template, redirect, url_for, flash
from flask_login import login_user, logout_user, login_required, current_user

from app.auth import auth_bp
from app.auth.forms import LoginForm
from app.models import User
from app.auth.permissions import role_required



@auth_bp.route("/login", methods=["GET", "POST"])
def login():

    if current_user.is_authenticated:
        if current_user.role == "admin":
            return redirect(url_for("admin.dashboard"))

        if current_user.role == "staff":
            return redirect(url_for("staff.dashboard"))

        logout_user()
        flash("Role akun tidak valid.", "danger")
        return redirect(url_for("auth.login"))

    form = LoginForm()

    if form.validate_on_submit():

        user = User.query.filter_by(
            username=form.username.data.strip()
        ).first()

        if user and user.check_password(form.password.data):

            if not user.is_active:
                flash("Akun sedang dinonaktifkan.", "danger")
                return render_template("auth/login.html", form=form)

            if user.role not in ("admin", "staff"):
                flash("Role akun tidak valid.", "danger")
                return render_template("auth/login.html", form=form)

            login_user(user)

            flash(
                f"Selamat datang, {user.full_name}!",
                "success"
            )

            if user.role == "admin":
                return redirect(url_for("admin.dashboard"))

            return redirect(url_for("staff.dashboard"))

        flash("Username atau password salah.", "danger")

    return render_template("auth/login.html", form=form)


@auth_bp.route("/logout", methods=["POST"])
@login_required
def logout():

    logout_user()

    flash("Kamu berhasil logout.", "success")

    return redirect(url_for("auth.login"))


# @auth_bp.route("/dashboard")
# @login_required
# def dashboard():

#     return render_template(
#         "auth/dashboard.html",
#         user=current_user
#     )

@auth_bp.route("/test-admin")
@role_required("admin")
def test_admin():
    return "Akses admin berhasil!"


@auth_bp.route("/test-staff")
@role_required("staff")
def test_staff():
    return "Akses staff berhasil!"