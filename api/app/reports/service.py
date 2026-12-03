"""Report rules: calculate the dashboard numbers when they are asked for, by calling the other features' services."""

from sqlalchemy import func

from ..areas.models import Area
from ..bookings.constants import ACTIVE_BOOKING_STATUSES
from ..bookings.models import Booking
from ..centres.models import CoolingCentre
from ..extensions import db
from ..requests import service as requests_service
from ..requests.models import SupportRequest

# Which request statuses count towards each dashboard number. Every status is in exactly one group.
OUTSTANDING = ("pending", "in_progress")
COMPLETED = ("completed",)
REJECTED = ("rejected",)


def request_counts():
    """Count the support requests that are outstanding, completed and rejected, and in total."""
    by_status = requests_service.count_by_status()

    return {
        "outstanding": sum(by_status[status] for status in OUTSTANDING),
        "completed": sum(by_status[status] for status in COMPLETED),
        "rejected": sum(by_status[status] for status in REJECTED),
        "total": sum(by_status.values()),
    }


OPEN_REQUEST_STATUSES = ["pending", "in_progress"]


def report_summary():
    """Return dashboard summary statistics."""

    # 1. Requests grouped by area
    area_counts = (
        db.session.query(
            SupportRequest.area_id,
            Area.name,
            func.count(SupportRequest.id),
        )
        .outerjoin(Area, SupportRequest.area_id == Area.id)
        .group_by(SupportRequest.area_id, Area.name)
        .all()
    )

    requests_by_area = [
        {
            "area_id": area_id,
            "area_name": area_name,
            "count": count,
        }
        for area_id, area_name, count in area_counts
    ]

    # 2. Requests grouped by category
    category_counts = (
        db.session.query(
            SupportRequest.category,
            func.count(SupportRequest.id),
        )
        .group_by(SupportRequest.category)
        .all()
    )

    requests_by_category = [
        {
            "category": category,
            "count": count,
        }
        for category, count in category_counts
    ]

    # 3. Cooling centre capacity and booked places
    # Only currently open cooling centres are included.
    total_capacity = (
        db.session.query(func.coalesce(func.sum(CoolingCentre.capacity), 0))
        .filter(CoolingCentre.status == "open")
        .scalar()
    )

    booked_places = (
        db.session.query(func.count(Booking.id))
        .join(Booking.centre)
        .filter(
            CoolingCentre.status == "open",
            Booking.status.in_(ACTIVE_BOOKING_STATUSES),
        )
        .scalar()
    )

    cooling_centres = {
        "total_capacity": total_capacity,
        "booked_places": booked_places,
        "available_places": total_capacity - booked_places,
    }

    # 4. Waiting times for open requests
    open_requests = SupportRequest.query.filter(
        SupportRequest.status.in_(OPEN_REQUEST_STATUSES)
    ).all()

    waiting_times = []

    for support_request in open_requests:
        waiting_time = support_request.waiting_time

        if waiting_time is not None:
            waiting_times.append(waiting_time.total_seconds())

    if waiting_times:
        average_seconds = round(sum(waiting_times) / len(waiting_times), 2)
        longest_seconds = round(max(waiting_times), 2)
    else:
        average_seconds = None
        longest_seconds = None

    open_request_waiting_times = {
        "average_seconds": average_seconds,
        "longest_seconds": longest_seconds,
    }

    return {
        "requests_by_area": requests_by_area,
        "requests_by_category": requests_by_category,
        "cooling_centres": cooling_centres,
        "open_request_waiting_times": open_request_waiting_times,
    }
