"""Centre and booking rules: the capacity check, the closed-centre check and reassignment.

triage reuses the capacity check from here, so the rule exists in one place only.
"""

"""Cooling centre services: database operations."""

from ..audit import constants as audit_types
from ..audit import service as audit_service
from ..extensions import db
from .models import CoolingCentre


def get_cooling_centres(filters):
    query = CoolingCentre.query

    if filters.get("area_id") is not None:
        query = query.filter_by(area_id=filters["area_id"])

    if filters.get("status"):
        query = query.filter_by(status=filters["status"])

    return query.order_by(CoolingCentre.name.asc()).all()


def create_cooling_centre(data):
    centre = CoolingCentre(**data)
    db.session.add(centre)
    db.session.flush()
    audit_service.create_audit_entry(
        action=audit_types.AuditAction.CENTRE_CREATE,
        details=f"New centre created: ID {centre.id}",
        entity_type=audit_types.EntityType.COOLING_CENTRE,
        entity_id=centre.id,
    )

    db.session.commit()
    return centre


def get_cooling_centre(centre_id):
    return db.session.get(CoolingCentre, centre_id)


def update_cooling_centre(centre, data):
    changes = {}

    # Record old values and apply only fields that actually changed
    for field, new_value in data.items():
        old_value = getattr(centre, field)

        if old_value != new_value:
            changes[field] = (old_value, new_value)
            setattr(centre, field, new_value)

    # Create one audit entry for each changed field
    for field, (old_value, new_value) in changes.items():
        if field == "capacity":
            action = audit_types.AuditAction.CENTRE_CAPACITY
        elif field == "status" and new_value == "closed":
            action = audit_types.AuditAction.CENTRE_CLOSE
        elif field == "status" and new_value == "open":
            action = audit_types.AuditAction.CENTRE_REOPEN
        else:
            action = audit_types.AuditAction.CENTRE_UPDATE

        audit_service.create_audit_entry(
            action=action,
            details=(
                f"Cooling centre {centre.id}: {field} changed "
                f"from {old_value!r} to {new_value!r}"
            ),
            entity_type=audit_types.EntityType.COOLING_CENTRE,
            entity_id=centre.id
        )

    # Save the centre changes and audit entries together
    db.session.commit()
    return centre
