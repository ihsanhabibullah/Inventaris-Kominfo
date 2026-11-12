from app.extensions import db
from sqlalchemy.dialects import mysql


class ReturnRequestItem(db.Model):
    __tablename__ = "return_request_items"

    id = db.Column(mysql.INTEGER(unsigned=True), primary_key=True)

    request_id = db.Column(
        mysql.INTEGER(unsigned=True),
        db.ForeignKey(
            "inventory_requests.id",
            ondelete="RESTRICT",
            onupdate="CASCADE"
        ),
        nullable=False
    )

    asset_id = db.Column(
        mysql.INTEGER(unsigned=True),
        db.ForeignKey("assets.id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False
    )

    reported_condition = db.Column(
        mysql.ENUM("good", "needs_repair", "unusable"),
        nullable=False
    )

    received_condition = db.Column(
        mysql.ENUM("good", "needs_repair", "unusable"),
        nullable=True
    )

    line_status = db.Column(
        mysql.ENUM("PENDING", "RECEIVED", "REJECTED"),
        nullable=False,
        server_default="PENDING"
    )

    admin_note = db.Column(db.Text, nullable=True)

    inspected_by = db.Column(
        mysql.INTEGER(unsigned=True),
        db.ForeignKey("users.id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=True
    )

    inspected_at = db.Column(db.DateTime, nullable=True)

    request = db.relationship(
        "InventoryRequest",
        back_populates="return_items"
    )

    asset = db.relationship("Asset")
    inspector = db.relationship("User")

    __table_args__ = (
        db.UniqueConstraint(
            "request_id",
            "asset_id",
            name="uq_return_request_asset"
        ),
        db.Index("idx_return_asset", "asset_id"),
        db.Index("idx_return_status", "line_status"),
    )