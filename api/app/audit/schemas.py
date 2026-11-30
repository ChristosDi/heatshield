"""Schemas: shape audit entries as JSON."""
from marshmallow import Schema, fields, validate
from .constants import ENTITY_TYPES


class AuditEntryResponseSchema(Schema):
    id = fields.Integer(dump_only=True)
    action = fields.String()
    occurred_at = fields.DateTime(dump_only=True)
    details = fields.String()
    entity_type = fields.String()
    entity_id = fields.Integer()
    staff_username = fields.String(allow_none=True)
    ai_gen = fields.Boolean()


class AuditEntryCreateSchema(Schema):
    action = fields.String(
        required=True,
        validate=validate.Length(min=1, max=50)
    )

    details = fields.String(required=True)

    entity_type = fields.String(
        required=True,
        validate=validate.OneOf(choices=license(ENTITY_TYPES.values())),
        error_messages="Invalid entity type"
    )

    entity_id = fields.Integer(required=True)

    staff_username = fields.String(
        allow_none=True,
        load_default=None
    )

    ai_gen = fields.Boolean(load_default=False)