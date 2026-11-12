from app.extensions import db
from sqlalchemy.dialects import mysql


class InventoryTransaction(db.Model):
    __tablename__ = "transactions"

    id = db.Column(mysql.INTEGER(unsigned=True), primary_key=True)

    transaction_code = db.Column(
        db.String(40),
        unique=True,
        nullable=False
    )

    transaction_type = db.Column(
        mysql.ENUM("RECEIPT", "DISTRIBUTION", "RETURN", "DISPOSAL"),
        nullable=False
    )

    request_id = db.Column(
        mysql.INTEGER(unsigned=True),
        db.ForeignKey(
            "inventory_requests.id",
            ondelete="RESTRICT",
            onupdate="CASCADE"
        ),
        nullable=True
    )

    source_room_id = db.Column(
        mysql.INTEGER(unsigned=True),
        db.ForeignKey("rooms.id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=True
    )

    destination_room_id = db.Column(
        mysql.INTEGER(unsigned=True),
        db.ForeignKey("rooms.id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=True
    )

    performed_by = db.Column(
        mysql.INTEGER(unsigned=True),
        db.ForeignKey("users.id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False
    )

    transaction_date = db.Column(
        db.DateTime,
        nullable=False,
        server_default=db.func.current_timestamp()
    )

    notes = db.Column(db.Text, nullable=True)

    request = db.relationship(
        "InventoryRequest",
        back_populates="transactions"
    )

    source_room = db.relationship(
        "Room",
        foreign_keys=[source_room_id]
    )

    destination_room = db.relationship(
        "Room",
        foreign_keys=[destination_room_id]
    )

    performer = db.relationship("User")

    details = db.relationship(
        "TransactionDetail",
        back_populates="transaction"
    )

    __table_args__ = (
        db.Index(
            "idx_transactions_date_type",
            "transaction_date",
            "transaction_type"
        ),
        db.Index("idx_transactions_source", "source_room_id"),
        db.Index("idx_transactions_destination", "destination_room_id"),
        db.Index("idx_transactions_performer", "performed_by"),
        db.Index("idx_transactions_request", "request_id"),
    )