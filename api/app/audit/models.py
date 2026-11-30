"""Model: Audit entry (ERD page 4)."""

from ..extensions import db
from datetime import datetime, timezone

class AuditEntry(db.Model):
    __tablename__ = "audit_entries"

    id = db.Column(db.Integer, primary_key=True)

    action = db.Column(db.String(50), nullable=False)
    occurred_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc)
    )
    details = db.Column(db.Text, nullable=False)

    # Composite target attribute
    entity_type = db.Column(db.String(50), nullable=False)
    entity_id = db.Column(db.Integer, nullable=False)

    # Foreign Key
    staff_username = db.Column(
        db.String(80),
        nullable=True
    )
    
    ai_gen = db.Column(
        db.Boolean(),
        default=False,
        nullable=False
    )
