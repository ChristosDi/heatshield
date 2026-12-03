from marshmallow import Schema, fields, validate


class ResidentCreateSchema(Schema):
    display_name = fields.String(
        required=True,
        validate=validate.Length(min=1, max=100),
    )
    contact_phone = fields.String(
        load_default=None,
        allow_none=True,
        validate=validate.Length(max=20),
    )
    postcode = fields.String(
        load_default=None,
        allow_none=True,
        validate=validate.Length(max=10),
    )


class ResidentOptionSchema(Schema):
    id = fields.Integer(dump_only=True)
    display_name = fields.String(required=True)
    contact_phone = fields.String(allow_none=True)
    postcode = fields.String(allow_none=True)