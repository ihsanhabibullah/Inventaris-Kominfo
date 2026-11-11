
from sqlalchemy import Index, func
from sqlalchemy.dialects import mysql

from app.extensions import db


class Item(db.Model):
    __tablename__ = "items"

    __table_args__ = (
        Index("idx_items_category", "category_id"),
        Index("idx_items_name", "item_name"),
    )

    id = db.Column(
        mysql.INTEGER(unsigned=True),
        primary_key=True,
        autoincrement=True
    )

    item_code = db.Column(
        db.String(30),
        nullable=False,
        unique=True
    )

    item_name = db.Column(
        db.String(150),
        nullable=False
    )

    category_id = db.Column(
        mysql.INTEGER(unsigned=True),
        db.ForeignKey(
            "categories.id",
            name="fk_items_category",
            ondelete="RESTRICT",
            onupdate="CASCADE"
        ),
        nullable=False
    )

    brand = db.Column(db.String(100), nullable=True)

    model = db.Column(db.String(100), nullable=True)

    description = db.Column(db.Text, nullable=True)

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

    # Relasi ke kategori
    category = db.relationship(
        "Category",
        back_populates="items"
    )

    # Satu jenis barang dapat memiliki banyak unit aset
    assets = db.relationship(
        "Asset",
        back_populates="item",
        lazy="select"
    )

    def __repr__(self):
        return f"<Item {self.item_code}: {self.item_name}>"
