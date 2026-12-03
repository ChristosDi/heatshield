# tests/test_model_relationships.py

import pytest
from app.areas.models import Area
from app.bookings.models import Booking
from app.centres.models import CoolingCentre
from app.extensions import db
from app.requests.models import SupportRequest
from app.residents.models import Resident
from sqlalchemy import inspect


def print_model(obj):
    if isinstance(obj, (list, tuple)):
        for item in obj:
            print_model(item)
        return

    for column in inspect(obj).mapper.column_attrs:
        print(f"{column.key} = {getattr(obj, column.key)!r}")


@pytest.fixture
def related_records(app):
    """Create fictional records linked through the model relationships."""
    with app.app_context():
        resident = Resident(display_name="Fictional Test Resident")
        area = Area(name="Fictional Test Area")

        db.session.add_all([resident, area])
        db.session.flush()  # Assign IDs before creating related records

        support_request = SupportRequest(
            description="Fictional request for cooling support",
            category="cooling_space",
            status="pending",
            resident=resident,
            area=area,
        )

        centre = CoolingCentre(
            name="Fictional Test Cooling Centre",
            capacity=10,
            status="open",
            location="Fictional test location",
            area=area,
        )

        db.session.add_all([support_request, centre])
        db.session.flush()

        booking = Booking(
            support_request=support_request,
            centre=centre,
            status="pending",
        )

        db.session.add(booking)
        db.session.commit()

        ids = {
            "resident_id": resident.id,
            "area_id": area.id,
            "request_id": support_request.id,
            "centre_id": centre.id,
            "booking_id": booking.id,
        }

        yield ids

        # Remove test records in dependency order
        db.session.delete(booking)
        db.session.delete(support_request)
        db.session.delete(centre)
        db.session.delete(resident)
        db.session.delete(area)
        db.session.commit()


def test_area_relationships_are_populated(app, related_records):
    with app.app_context():
        area = db.session.get(Area, related_records["area_id"])
        support_request = db.session.get(SupportRequest, related_records["request_id"])
        centre = db.session.get(CoolingCentre, related_records["centre_id"])

        # Area -> many support requests / cooling centres
        assert support_request in area.requests
        assert centre in area.cooling_centres

        # SupportRequest / CoolingCentre -> their Area
        assert support_request.area == area
        assert centre.area == area


def test_resident_relationship_is_populated(app, related_records):
    with app.app_context():
        resident = db.session.get(Resident, related_records["resident_id"])
        support_request = db.session.get(SupportRequest, related_records["request_id"])

        assert support_request in resident.requests
        assert support_request.resident == resident


def test_booking_relationships_are_populated(app, related_records):
    with app.app_context():
        booking = db.session.get(Booking, related_records["booking_id"])
        support_request = db.session.get(SupportRequest, related_records["request_id"])
        centre = db.session.get(CoolingCentre, related_records["centre_id"])

        # Booking -> SupportRequest and CoolingCentre
        assert booking.support_request == support_request
        assert booking.centre == centre

        # SupportRequest / CoolingCentre -> their bookings
        assert booking in support_request.bookings
        assert booking in centre.bookings


def test_relationships_populate_after_reload(app, related_records):
    with app.app_context():
        db.session.expire_all()

        area = db.session.get(Area, related_records["area_id"])
        support_request = db.session.get(SupportRequest, related_records["request_id"])
        centre = db.session.get(CoolingCentre, related_records["centre_id"])
        booking = db.session.get(Booking, related_records["booking_id"])

        assert support_request in area.requests
        assert centre in area.cooling_centres
        assert support_request.area == area
        assert centre.area == area

        assert booking.support_request == support_request
        assert booking.centre == centre
        assert booking in support_request.bookings
        assert booking in centre.bookings
