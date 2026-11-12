
from flask_login import UserMixin
from sqlalchemy.dialects import mysql
from sqlalchemy import func
from werkzeug.security import generate_password_hash, check_password_hash

from app.extensions import db


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(
        mysql.INTEGER(unsigned=True),
        primary_key=True,
        autoincrement=True
    )

    full_name = db.Column(
        db.String(150),
        nullable=False
    )

    username = db.Column(
        db.String(50),
        unique=True,
        nullable=False
    )

    password_hash = db.Column(
        db.String(255),
        nullable=False
    )

    role = db.Column(
        mysql.ENUM("admin", "staff"),
        nullable=False
    )

    room_id = db.Column(
        mysql.INTEGER(unsigned=True),
        db.ForeignKey(
            "rooms.id",
            name="fk_users_room",
            ondelete="RESTRICT",
            onupdate="CASCADE"
        ),
        unique=True,
        nullable=True
    )

    is_active = db.Column(
        db.Boolean,
        nullable=False,
        default=True,
        server_default="1"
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

    # Relasi dengan ruangan
    room = db.relationship(
        "Room",
        back_populates="assigned_user",
        foreign_keys=[room_id]
    )

    # Membuat password hash
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    # Memverifikasi password
    def check_password(self, password):
        return check_password_hash(
            self.password_hash,
            password
        )

    def __repr__(self):
        return f"<User {self.username}: {self.role}>"
