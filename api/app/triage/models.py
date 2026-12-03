"""Model: AI suggestion (ERD page 4).

A suggestion is never a decision. It keeps the AI's own answer exactly as it came back,
and only a staff member's approve or edit changes the support request itself.
"""
from datetime import UTC, datetime

from ..extensions import db

# "failed" from the ERD is not stored: when the AI fails, nothing is saved and staff carry on by hand.
STATUSES = ["pending", "approved", "edited", "rejected"]


def utc_now():
    return datetime.now(UTC)


class AiSuggestion(db.Model):
    __tablename__ = "ai_suggestions"
    __table_args__ = (
        db.CheckConstraint(
            "status IN ('pending', 'approved', 'edited', 'rejected')", name="status_allowed"
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    request_id = db.Column(
        db.Integer, db.ForeignKey("support_requests.id", ondelete="CASCADE"), nullable=False, index=True
    )
    status = db.Column(db.String(20), nullable=False, default="pending")
    source = db.Column(db.String(10), nullable=False)  # "fake" or "real", so a mock is never mistaken for the AI

    # The AI's answer, kept as it came back (checked by the adapter and by triage before saving)
    summary = db.Column(db.Text, nullable=False)
    missing_info = db.Column(db.JSON, nullable=False)  # a list of short texts
    medical_advice_flag = db.Column(db.Boolean, nullable=False)
    suggested_category = db.Column(db.String(50), nullable=False)
    suggested_priority = db.Column(db.String(20), nullable=False)  # operational priority, never clinical
    rationale = db.Column(db.Text, nullable=False)
    support_option = db.Column(db.Text, nullable=False)

    created_at = db.Column(db.DateTime(timezone=True), default=utc_now, nullable=False)
    # Filled in when a staff member approves, edits or rejects the suggestion
    decided_at = db.Column(db.DateTime(timezone=True), nullable=True)
    decided_by = db.Column(db.String(80), nullable=True)  # staff username: staff users live in Django

    support_request = db.relationship("SupportRequest")
