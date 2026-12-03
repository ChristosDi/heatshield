"""Area rules. This is the only place they live."""

from ..audit import constants as audit_types
from ..audit import service as audit_service
from ..extensions import db
from .models import Area


def get_all_areas():
    return Area.query.order_by(Area.name).all()


def create_area(data):
    name = data["name"].strip()

    if not name:
        raise ValueError("Area name cannot be blank")

    # Check for a duplicate name, ignoring capitalization.
    existing_area = Area.query.filter(
        db.func.lower(Area.name) == name.lower()
    ).first()

    if existing_area:
        raise ValueError(f"Area '{name}' already exists")

    area = Area(name=name)
    db.session.add(area)

    # Insert within the current transaction and populate area.id.
    db.session.flush()

    audit_service.create_audit_entry(
        action=audit_types.AuditAction.AREA_CREATE,
        details=f"New area created: Name {name}",
        entity_type=audit_types.EntityType.AREA,
        entity_id=area.id,
    )

    db.session.commit()
    return area