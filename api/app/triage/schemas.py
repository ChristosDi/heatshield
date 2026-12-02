"""Schemas: validate staff decisions on suggestions and shape the JSON output."""
from marshmallow import Schema, fields, validate

from ..requests.constants import CATEGORIES, PRIORITIES
from .models import STATUSES


class SuggestionResponseSchema(Schema):
    """One AI suggestion. Until it is approved or edited it is only a suggestion, not a decision."""

    id = fields.Integer(dump_only=True)
    request_id = fields.Integer(dump_only=True)
    request_reference = fields.Function(
        lambda suggestion: suggestion.support_request.reference, dump_only=True
    )
    status = fields.String(
        dump_only=True,
        metadata={"enum": STATUSES, "description": "pending until a staff member decides"},
    )
    source = fields.String(
        dump_only=True,
        metadata={"description": '"fake" is a recorded mock answer, "real" came from the AI service'},
    )
    summary = fields.String(dump_only=True)
    missing_info = fields.List(fields.String(), dump_only=True)
    medical_advice_flag = fields.Boolean(dump_only=True)
    suggested_category = fields.String(dump_only=True)
    suggested_priority = fields.String(
        dump_only=True, metadata={"description": "operational priority, never a clinical assessment"}
    )
    rationale = fields.String(dump_only=True)
    support_option = fields.String(dump_only=True)
    created_at = fields.DateTime(dump_only=True)
    decided_at = fields.DateTime(dump_only=True, allow_none=True)
    decided_by = fields.String(dump_only=True, allow_none=True)


class SuggestionEditSchema(Schema):
    """The staff member's own values. They are saved to the request instead of the AI's."""

    category = fields.String(
        required=True,
        validate=validate.OneOf(CATEGORIES),
        metadata={"enum": CATEGORIES, "example": "welfare_visit"},
    )
    operational_priority = fields.String(
        required=True,
        validate=validate.OneOf(PRIORITIES),
        metadata={"enum": PRIORITIES, "example": "urgent"},
    )
