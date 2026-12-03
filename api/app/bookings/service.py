"""Services: booking management and capacity validation."""

from functools import wraps

from sqlalchemy import text

from ..audit import constants as audit_types
from ..audit import service as audit_service
from ..audit.constants import AUDIT_ACTIONS
from ..centres.models import CoolingCentre
from ..extensions import db
from ..requests.models import SupportRequest
from .constants import ACTIVE_BOOKING_STATUSES
from .models import Booking


class CentreAvailabilityError(Exception):
    """Raised when a cooling centre is closed or has no available spaces."""

def begin_booking_transaction():
    """Acquire an SQLite write lock before validating booking capacity."""

    db.session.execute(text("BEGIN IMMEDIATE"))

def booking_transaction(function):
    """Roll back the booking transaction if an operation fails."""

    @wraps(function)
    def wrapper(*args, **kwargs):
        try:
            return function(*args, **kwargs)
        except Exception:
            db.session.rollback()
            raise

    return wrapper


def get_all_bookings(filters=None):
    """Retrieve all bookings, optionally applying filters."""

    query = Booking.query

    if filters:
        if filters.get("request_id"):
            query = query.filter_by(
                request_id=filters["request_id"]
            )

        if filters.get("centre_id"):
            query = query.filter_by(
                centre_id=filters["centre_id"]
            )

        if filters.get("status"):
            query = query.filter_by(
                status=filters["status"]
            )

    return query.order_by(Booking.created_at.desc()).all()


def get_booking(booking_id):
    """Retrieve a booking by its ID."""

    return db.session.get(Booking, booking_id)


def check_centre_availability(centre, exclude_booking_id=None):
    """Check whether a cooling centre is open and has capacity."""

    if centre.status != "open":
        raise CentreAvailabilityError("Cooling centre is closed")

    query = Booking.query.filter(
        Booking.centre_id == centre.id,
        Booking.status.in_(ACTIVE_BOOKING_STATUSES)
    )

    # Exclude the current booking when updating or reassigning.
    if exclude_booking_id is not None:
        query = query.filter(
            Booking.id != exclude_booking_id
        )

    occupied_places = query.count()

    if occupied_places >= centre.capacity:
        raise CentreAvailabilityError("Cooling centre is at full capacity")

    return True


@booking_transaction
def create_booking(data):
    """Create a pending booking after validating the request and centre."""


    begin_booking_transaction()


    support_request = db.session.get(
        SupportRequest,
        data["request_id"]
    )

    if support_request is None:
        raise LookupError("Support request not found")

    if support_request.category != "cooling_space":
        raise ValueError(
            "Only cooling-space requests can have bookings"
        )

    centre = db.session.get(
        CoolingCentre,
        data["centre_id"]
    )

    if centre is None:
        raise LookupError("Cooling centre not found")

    check_centre_availability(centre)

    booking = Booking(
        request_id=support_request.id,
        centre_id=centre.id,
        status="pending"
    )

    db.session.add(booking)
    
    db.session.flush()
    
    audit_service.create_audit_entry(
        action=audit_types.AuditAction.BOOKING_CREATE,
        details=f"New bookings made: ID {booking.id}, Centre: {booking.centre.name}",
        entity_type=audit_types.EntityType.BOOKING,
        entity_id=booking.id,
    )

    db.session.commit()
    return booking


@booking_transaction
def update_booking(booking_id, data):
    """Update a booking after validating centre availability."""

    begin_booking_transaction()

    booking = get_booking(booking_id)
    if booking is None:
        raise LookupError("Booking not found")

    # Save the original values before applying changes.
    old_centre_id = booking.centre_id
    old_status = booking.status

    new_centre_id = data.get("centre_id", old_centre_id)
    new_status = data.get("status", old_status)

    centre = db.session.get(CoolingCentre, new_centre_id)
    if centre is None:
        raise LookupError("Cooling centre not found")

    if new_status in ACTIVE_BOOKING_STATUSES:
        check_centre_availability(
            centre,
            exclude_booking_id=booking.id,
        )

    # Apply the validated changes.
    booking.centre_id = new_centre_id
    booking.status = new_status

    # Create a separate audit entry for each actual change.
    if old_centre_id != new_centre_id:
        audit_service.create_audit_entry(
            action=audit_types.AuditAction.BOOKING_REASSIGN,
            details=(
                f"Booking {booking.id} reassigned from centre "
                f"{old_centre_id} to centre {new_centre_id}"
            ),
            entity_type=audit_types.EntityType.BOOKING,
            entity_id=booking.id
        )

    if old_status != new_status:
        status_actions = {
            "approved": audit_types.AuditAction.BOOKING_APPROVE,
            "cancelled": audit_types.AuditAction.BOOKING_CANCEL,
            "flagged": audit_types.AuditAction.BOOKING_FLAG_AFFECTED,
        }

        action = status_actions.get(
            new_status,
            audit_types.AuditAction.BOOKING_STATUS,
        )

        audit_service.create_audit_entry(
            action=action,
            details=(
                f"Booking {booking.id} status changed "
                f"from {old_status} to {new_status}"
            ),
            entity_type=audit_types.EntityType.BOOKING,
            entity_id=booking.id
        )

    db.session.commit()
    return booking


def delete_booking(booking):
    """Delete a booking from the database."""

    db.session.delete(booking)

    audit_service.create_audit_entry(
        action=audit_types.AuditAction.BOOKING_DELETE,
        details=f"Booking with ID {booking.id} was deleted",
        entity_id=booking.id,
        entity_type=audit_types.EntityType.BOOKING
    )
    db.session.commit()
