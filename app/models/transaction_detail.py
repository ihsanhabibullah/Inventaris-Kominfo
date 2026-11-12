from app.extensions import db
from sqlalchemy.dialects import mysql


class TransactionDetail(db.Model):
    __tablename__ = "transaction_details"

    id = db.Column(mysql.INTEGER(unsigned=True), primary_key=True)

    transaction_id = db.Column(
        mysql.INTEGER(unsigned=True),
        db.ForeignKey(
            "transactions.id",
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

    condition_before = db.Column(
        mysql.ENUM("good", "needs_repair", "unusable"),
        nullable=True
    )

    condition_after = db.Column(
        mysql.ENUM("good", "needs_repair", "unusable"),
        nullable=True
    )

    notes = db.Column(db.Text, nullable=True)

    transaction = db.relationship(
        "InventoryTransaction",
        back_populates="details"
    )

    asset = db.relationship("Asset")

    __table_args__ = (
        db.UniqueConstraint(
            "transaction_id",
            "asset_id",
            name="uq_transaction_asset"
        ),
        db.Index("idx_transaction_details_asset", "asset_id"),
    )