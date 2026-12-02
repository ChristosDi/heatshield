from marshmallow import Schema, fields, validate


class ResidentOptionSchema(Schema):
    id = fields.Integer(dump_only=True)
    display_name = fields.String(
        required=True,
        validate=validate.Length(min=1, max=100),
    )
    contact_phone = fields.String(
        allow_none=True,
        validate=validate.Length(max=20),
    )
    postcode = fields.String(
        allow_none=True,
        validate=validate.Length(max=10),
    )