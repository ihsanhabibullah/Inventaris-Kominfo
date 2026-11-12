from app.extensions import db
from sqlalchemy.dialects import mysql


class DistributionRequestItem(db.Model):
    __tablename__ = "distribution_request_items"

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

    item_id = db.Column(
        mysql.INTEGER(unsigned=True),
        db.ForeignKey("items.id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False
    )

    requested_qty = db.Column(mysql.INTEGER(unsigned=True), nullable=False)
    approved_qty = db.Column(
        mysql.INTEGER(unsigned=True),
        nullable=False,
        server_default="0"
    )
    fulfilled_qty = db.Column(
        mysql.INTEGER(unsigned=True),
        nullable=False,
        server_default="0"
    )

    line_status = db.Column(
        mysql.ENUM(
            "PENDING",
            "APPROVED",
            "PARTIALLY_FULFILLED",
            "FULFILLED",
            "REJECTED"
        ),
        nullable=False,
        server_default="PENDING"
    )

    notes = db.Column(db.Text, nullable=True)

    request = db.relationship(
        "InventoryRequest",
        back_populates="distribution_items"
    )

    item = db.relationship("Item")

    __table_args__ = (
        db.UniqueConstraint(
            "request_id",
            "item_id",
            name="uq_distribution_request_item"
        ),
        db.Index("idx_distribution_item", "item_id"),
    )