from marshmallow import Schema, fields, validate


class VolunteerCreateSchema(Schema):
    display_name = fields.String(
        required=True,
        validate=validate.Length(min=1, max=100),
        metadata={"description": "Volunteer display name", "example": "Alex Taylor"},
    )


class VolunteerResponseSchema(Schema):
    id = fields.Integer(
        dump_only=True,
        metadata={"description": "System-generated volunteer ID", "example": 1},
    )
    display_name = fields.String(
        required=True,
        metadata={"description": "Volunteer display name", "example": "Alex Taylor"},
    )

class VolunteerNameSearchSchema(Schema):
    name = fields.String(
        required=True,
        validate=validate.Length(min=1),
        metadata={"description": "Name text to search for, such as 'Alex'."},
    )