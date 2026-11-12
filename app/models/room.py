
from sqlalchemy.dialects import mysql
from sqlalchemy import func

from app.extensions import db


class Room(db.Model):
    __tablename__ = "rooms"

    id = db.Column(
        mysql.INTEGER(unsigned=True),
        primary_key=True,
        autoincrement=True
    )

    room_code = db.Column(
        db.String(20),
        unique=True,
        nullable=False
    )

    room_name = db.Column(
        db.String(100),
        nullable=False
    )

    room_type = db.Column(
        mysql.ENUM("WAREHOUSE", "OFFICE"),
        nullable=False,
        default="OFFICE",
        server_default="OFFICE"
    )

    description = db.Column(db.Text, nullable=True)

    is_active = db.Column(
        db.Boolean,
        nullable=False,
        default=True,
        server_default="1"
    )

    warehouse_guard = db.Column(
        mysql.TINYINT,
        nullable=True
    )

    created_at = db.Column(
        db.DateTime,
        nullable=False,
        server_default=func.current_timestamp()
    )

    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        server_default=func.current_timestamp(),
        onupdate=func.current_timestamp()
    )

    # Relasi satu ruangan dengan maksimal satu akun staf
    assigned_user = db.relationship(
        "User",
        back_populates="room",
        uselist=False,
        foreign_keys="User.room_id"
    )

    # Relasi satu ruangan dengan banyak aset
    assets = db.relationship(
        "Asset",
        back_populates="room",
        lazy="select"
    )

    def __repr__(self):
        return f"<Room {self.room_code}: {self.room_name}>"
