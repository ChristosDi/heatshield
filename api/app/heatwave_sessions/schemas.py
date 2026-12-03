from marshmallow import Schema, ValidationError, fields, validates_schema


class HeatwaveSessionCreateSchema(Schema):
    starts_at = fields.DateTime(required=True)
    ends_at = fields.DateTime(required=True)
    volunteer_id = fields.Integer(allow_none=True, load_default=None)

    @validates_schema
    def validate_session_times(self, data, **kwargs):
        if data["ends_at"] <= data["starts_at"]:
            raise ValidationError({
                "ends_at": ["Must be later than starts_at."]
            })


class HeatwaveSessionUpdateSchema(Schema):
    starts_at = fields.DateTime()
    ends_at = fields.DateTime()
    volunteer_id = fields.Integer(allow_none=True)


class HeatwaveSessionResponseSchema(Schema):
    id = fields.Integer(dump_only=True)
    starts_at = fields.DateTime()
    ends_at = fields.DateTime()
    volunteer_id = fields.Integer(allow_none=True)