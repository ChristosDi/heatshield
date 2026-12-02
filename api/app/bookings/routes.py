"""Booking routes: handle input, call services and return JSON."""

from flask.views import MethodView
from flask_smorest import Blueprint, abort

from ..common.auth import authenticate_request
from . import service
from .schemas import (
    BookingCreateSchema,
    BookingFilterSchema,
    BookingResponseSchema,
    BookingUpdateSchema,
)

blp = Blueprint(
    "bookings",
    __name__,
    url_prefix="/api/bookings",
    description="Cooling-space booking management",
)


@blp.before_request
def protect_blueprint():
    return authenticate_request()


@blp.route("/")
class BookingList(MethodView):

    @blp.doc(
        summary="List bookings",
        description=(
            "Returns cooling-space bookings. Results can be filtered by "
            "request ID, cooling-centre ID, and booking status."
        ),
    )
    @blp.arguments(BookingFilterSchema, location="query")
    @blp.response(200, BookingResponseSchema(many=True))
    @blp.alt_response(401, description="Authentication required or token invalid")
    def get(self, filters):
        """Retrieve and filter cooling-space bookings."""
        return service.get_all_bookings(filters)

    @blp.doc(
        summary="Create a booking",
        description=(
            "Creates a pending booking for a cooling-space support request. "
            "The support request must exist and have category 'cooling_space'. "
            "The selected centre must be open and have available capacity."
        ),
    )
    @blp.arguments(BookingCreateSchema)
    @blp.response(201, BookingResponseSchema)
    @blp.alt_response(400, description="Invalid request data or schema validation failed")
    @blp.alt_response(401, description="Authentication required or token invalid")
    @blp.alt_response(404, description="Support request or cooling centre not found")
    @blp.alt_response(409, description="Cooling centre is closed or at full capacity")
    def post(self, data):
        """Create a pending cooling-space booking."""
        try:
            return service.create_booking(data)
        except LookupError as error:
            abort(404, message=str(error))
        except service.CentreAvailabilityError as error:
            abort(409, message=str(error))
        except ValueError as error:
            abort(400, message=str(error))


@blp.route("/<int:booking_id>")
class BookingDetail(MethodView):

    @blp.doc(
        summary="Get a booking",
        description="Returns the booking with the specified ID.",
    )
    @blp.response(200, BookingResponseSchema)
    @blp.alt_response(401, description="Authentication required or token invalid")
    @blp.alt_response(404, description="Booking not found")
    def get(self, booking_id):
        """Retrieve a specific booking."""
        booking = service.get_booking(booking_id)

        if booking is None:
            abort(404, message="Booking not found")

        return booking

    @blp.doc(
        summary="Update a booking",
        description=(
            "Updates the booking's status and/or assigned cooling centre. "
            "A booking cannot be assigned to a closed or full centre when "
            "its new status is active."
        ),
    )
    @blp.arguments(BookingUpdateSchema)
    @blp.response(200, BookingResponseSchema)
    @blp.alt_response(400, description="Invalid booking update")
    @blp.alt_response(401, description="Authentication required or token invalid")
    @blp.alt_response(404, description="Booking or cooling centre not found")
    @blp.alt_response(409, description="Cooling centre is closed or at full capacity")
    def patch(self, data, booking_id):
        """Update a booking's status or cooling centre."""
        try:
            return service.update_booking(booking_id, data)
        except LookupError as error:
            abort(404, message=str(error))
        except service.CentreAvailabilityError as error:
            abort(409, message=str(error))
        except ValueError as error:
            abort(400, message=str(error))

    @blp.doc(
        summary="Delete a booking",
        description="Deletes the booking with the specified ID.",
    )
    @blp.response(204)
    @blp.alt_response(401, description="Authentication required or token invalid")
    @blp.alt_response(404, description="Booking not found")
    def delete(self, booking_id):
        """Delete a booking."""
        booking = service.get_booking(booking_id)

        if booking is None:
            abort(404, message="Booking not found")

        service.delete_booking(booking)