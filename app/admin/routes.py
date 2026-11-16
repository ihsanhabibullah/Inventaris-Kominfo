
from flask import render_template, redirect, url_for, flash
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.admin import admin_bp
from app.admin.forms import RoomForm
from app.auth.permissions import role_required
from app.extensions import db
from app.models import Room


# ==================================================
# ADMIN DASHBOARD
# ==================================================

@admin_bp.route("/dashboard")
@role_required("admin")
def dashboard():
    return render_template("admin/dashboard.html")


# ==================================================
# MANAJEMEN RUANGAN - READ
# ==================================================

@admin_bp.route("/rooms")
@role_required("admin")
def rooms():
    stmt = (
        select(Room)
        .order_by(
            Room.room_type.asc(),
            Room.room_name.asc()
        )
    )

    rooms_data = db.session.scalars(stmt).all()

    return render_template(
        "admin/rooms/index.html",
        rooms=rooms_data
    )


# ==================================================
# MANAJEMEN RUANGAN - CREATE
# ==================================================

@admin_bp.route(
    "/rooms/create",
    methods=["GET", "POST"]
)
@role_required("admin")
def create_room():
    form = RoomForm()

    if form.validate_on_submit():

        room = Room(
            room_code=form.room_code.data,
            room_name=form.room_name.data,
            room_type="OFFICE",
            description=form.description.data.strip() or None,
            warehouse_guard=None,
            is_active=True
        )

        try:
            db.session.add(room)
            db.session.commit()

            flash(
                "Ruangan berhasil ditambahkan.",
                "success"
            )

            return redirect(
                url_for("admin.rooms")
            )

        except IntegrityError:
            db.session.rollback()

            flash(
                "Gagal menyimpan ruangan. "
                "Kode ruangan mungkin sudah digunakan.",
                "danger"
            )

    return render_template(
        "admin/rooms/create.html",
        form=form
    )
