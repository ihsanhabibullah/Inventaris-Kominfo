from app.extensions import db
from sqlalchemy.dialects import mysql


class InventoryRequest(db.Model):
    __tablename__ = "inventory_requests"

    id = db.Column(mysql.INTEGER(unsigned=True), primary_key=True)
    request_code = db.Column(db.String(40), unique=True, nullable=False)

    request_type = db.Column(
        mysql.ENUM("DISTRIBUTION", "RETURN"),
        nullable=False
    )

    requester_id = db.Column(
        mysql.INTEGER(unsigned=True),
        db.ForeignKey("users.id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False
    )

    requester_room_id = db.Column(
        mysql.INTEGER(unsigned=True),
        db.ForeignKey("rooms.id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False
    )

    requested_at = db.Column(
        db.DateTime,
        nullable=False,
        server_default=db.func.current_timestamp()
    )

    reviewed_by = db.Column(
        mysql.INTEGER(unsigned=True),
        db.ForeignKey("users.id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=True
    )

    reviewed_at = db.Column(db.DateTime, nullable=True)

    status = db.Column(
        mysql.ENUM(
            "PENDING",
            "APPROVED",
            "PARTIALLY_COMPLETED",
            "COMPLETED",
            "REJECTED",
            "CANCELLED"
        ),
        nullable=False,
        server_default="PENDING"
    )

    reason = db.Column(db.Text, nullable=True)
    admin_notes = db.Column(db.Text, nullable=True)

    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        server_default=db.func.current_timestamp(),
        onupdate=db.func.current_timestamp()
    )

    requester = db.relationship(
        "User",
        foreign_keys=[requester_id]
    )

    reviewer = db.relationship(
        "User",
        foreign_keys=[reviewed_by]
    )

    requester_room = db.relationship("Room")

    distribution_items = db.relationship(
        "DistributionRequestItem",
        back_populates="request"
    )

    return_items = db.relationship(
        "ReturnRequestItem",
        back_populates="request"
    )

    transactions = db.relationship(
        "InventoryTransaction",
        back_populates="request"
    )