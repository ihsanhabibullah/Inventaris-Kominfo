from app.extensions import db
from sqlalchemy.dialects import mysql


class AuditLog(db.Model):
    __tablename__ = "audit_logs"

    id = db.Column(mysql.BIGINT(unsigned=True), primary_key=True)

    user_id = db.Column(
        mysql.INTEGER(unsigned=True),
        db.ForeignKey("users.id", ondelete="SET NULL", onupdate="CASCADE"),
        nullable=True
    )

    action = db.Column(db.String(50), nullable=False)
    description = db.Column(db.Text, nullable=True)
    ip_address = db.Column(db.String(45), nullable=True)

    created_at = db.Column(
        db.DateTime,
        nullable=False,
        server_default=db.func.current_timestamp()
    )

    user = db.relationship("User")

    __table_args__ = (
        db.Index("idx_audit_user_date", "user_id", "created_at"),
        db.Index("idx_audit_action_date", "action", "created_at"),
    )