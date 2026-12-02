"""Schemas: shape the report numbers as JSON."""

from marshmallow import Schema, fields


class RequestCountsSchema(Schema):
    """How many support requests are outstanding, completed and rejected."""

    outstanding = fields.Integer(
        required=True,
        metadata={
            "description": "Requests still being worked on: pending or in progress.",
            "example": 3,
        },
    )

    completed = fields.Integer(
        required=True,
        metadata={"description": "Requests that are completed.", "example": 3},
    )

    rejected = fields.Integer(
        required=True,
        metadata={
            "description": "Requests that were rejected, so neither outstanding nor completed.",
            "example": 1,
        },
    )

    total = fields.Integer(
        required=True,
        metadata={
            "description": "All stored requests. Equals outstanding + completed + rejected.",
            "example": 7,
        },
    )


from marshmallow import Schema, fields


class RequestsByAreaSchema(Schema):
    area_id = fields.Integer(allow_none=True)
    area_name = fields.String(allow_none=True)
    count = fields.Integer()


class RequestsByCategorySchema(Schema):
    category = fields.String()
    count = fields.Integer()


class CoolingCentreSummarySchema(Schema):
    total_capacity = fields.Integer()
    booked_places = fields.Integer()
    available_places = fields.Integer()


class WaitingTimeSummarySchema(Schema):
    average_seconds = fields.Float(allow_none=True)
    longest_seconds = fields.Float(allow_none=True)


class ReportSummarySchema(Schema):
    requests_by_area = fields.List(fields.Nested(RequestsByAreaSchema))
    requests_by_category = fields.List(fields.Nested(RequestsByCategorySchema))
    cooling_centres = fields.Nested(CoolingCentreSummarySchema)
    open_request_waiting_times = fields.Nested(WaitingTimeSummarySchema)
