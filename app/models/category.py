
from sqlalchemy import func
from sqlalchemy.dialects import mysql

from app.extensions import db


class Category(db.Model):
    __tablename__ = "categories"

    id = db.Column(
        mysql.INTEGER(unsigned=True),
        primary_key=True,
        autoincrement=True
    )

    category_name = db.Column(
        db.String(100),
        nullable=False,
        unique=True
    )

    description = db.Column(db.Text, nullable=True)

    created_at = db.Column(
        db.DateTime,
        nullable=False,
        server_default=func.current_timestamp()
    )

    # Relasi kategori dengan jenis barang
    items = db.relationship(
        "Item",
        back_populates="category",
        lazy="select"
    )

    def __repr__(self):
        return f"<Category {self.category_name}>"
