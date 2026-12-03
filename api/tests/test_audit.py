# tests/test_audit.py

import pytest
from flask import g
from app.areas.models import Area
from app.audit.models import AuditEntry
from app.centres import service
from app.centres.models import CoolingCentre
from app.extensions import db
from sqlalchemy import inspect


def print_model(obj):
    if isinstance(obj, (list, tuple)):
        for item in obj:
            print_model(item)
        return

    for column in inspect(obj).mapper.column_attrs:
        print(f"{column.key} = {getattr(obj, column.key)!r}")

@pytest.fixture
def cooling_centre(app):
    with app.app_context():
        area = Area(name="Audit Test Area")
        db.session.add(area)
        db.session.flush()

        centre = CoolingCentre(
            name="Audit Test Centre",
            capacity=10,
            status="open",
            location="Fictional test location",
            area=area,
        )
        db.session.add(centre)
        db.session.commit()

        centre_id = centre.id
        yield centre_id

        # Clean up audit entries and test records
        AuditEntry.query.filter_by(entity_id=centre_id).delete()
        db.session.delete(centre)
        db.session.delete(area)
        db.session.commit()


def test_updating_centre_capacity_creates_audit_entry(app, cooling_centre):
    with app.app_context():
        g.staff_username = "test_user"
        g.staff_user_id = 1
        g.staff_role = "admin"
        centre = db.session.get(CoolingCentre, cooling_centre)

        service.update_cooling_centre(centre, {"capacity": 15})

        audit_entry = AuditEntry.query.filter_by(
            entity_type="cooling_centre",
            entity_id=centre.id,
            action="centre.capacity",
        ).one()

        print_model(audit_entry)

        assert audit_entry.staff_username == "test_user"
        assert centre.capacity == 15
        assert "capacity" in audit_entry.details
        assert "10" in audit_entry.details
        assert "15" in audit_entry.details


def test_closing_centre_creates_audit_entry(app, cooling_centre):
    with app.app_context():
        g.staff_username = "test_user"
        g.staff_user_id = 1
        g.staff_role = "admin"
        centre = db.session.get(CoolingCentre, cooling_centre)

        service.update_cooling_centre(centre, {"status": "closed"})

        audit_entry = AuditEntry.query.filter_by(
            entity_type="cooling_centre",
            entity_id=centre.id,
            action="centre.close",
        ).one()

        assert audit_entry.staff_username == "test_user"
        assert centre.status == "closed"
        assert "open" in audit_entry.details
        assert "closed" in audit_entry.details

def test_unchanged_centre_value_does_not_create_audit_entry(
    app, cooling_centre
):
    with app.app_context():
        g.staff_username = "test_user"
        g.staff_user_id = 1
        g.staff_role = "admin"
        centre = db.session.get(CoolingCentre, cooling_centre)

        service.update_cooling_centre(centre, {"capacity": 10})

        entries = AuditEntry.query.filter_by(
            entity_type="cooling_centre",
            entity_id=centre.id,
        ).all()

        assert entries == []