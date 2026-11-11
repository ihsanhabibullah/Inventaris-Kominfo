
from sqlalchemy import Index, func
from sqlalchemy.dialects import mysql

from app.extensions import db


class Asset(db.Model):
    __tablename__ = "assets"

    __table_args__ = (
        Index("idx_assets_item_room", "item_id", "room_id"),
        Index("idx_assets_room_status", "room_id", "asset_status"),
        Index("idx_assets_condition", "condition_status"),
    )

    id = db.Column(
        mysql.INTEGER(unsigned=True),
        primary_key=True,
        autoincrement=True
    )

    inventory_number = db.Column(
        db.String(50),
        nullable=False,
        unique=True
    )

    item_id = db.Column(
        mysql.INTEGER(unsigned=True),
        db.ForeignKey(
            "items.id",
            name="fk_assets_item",
            ondelete="RESTRICT",
            onupdate="CASCADE"
        ),
        nullable=False
    )

    serial_number = db.Column(
        db.String(100),
        nullable=True
    )

    room_id = db.Column(
        mysql.INTEGER(unsigned=True),
        db.ForeignKey(
            "rooms.id",
            name="fk_assets_room",
            ondelete="RESTRICT",
            onupdate="CASCADE"
        ),
        nullable=True
    )

    condition_status = db.Column(
        mysql.ENUM(
            "good",
            "needs_repair",
            "unusable"
        ),
        nullable=False,
        default="good",
        server_default="good"
    )

    asset_status = db.Column(
        mysql.ENUM(
            "ACTIVE",
            "DISPOSED"
        ),
        nullable=False,
        default="ACTIVE",
        server_default="ACTIVE"
    )

    notes = db.Column(db.Text, nullable=True)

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

    # Relasi dengan jenis barang
    item = db.relationship(
        "Item",
        back_populates="assets"
    )

    # Relasi dengan ruangan
    room = db.relationship(
        "Room",
        back_populates="assets"
    )

    def __repr__(self):
        return f"<Asset {self.inventory_number}>"
