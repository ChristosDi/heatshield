from ..extensions import db
from .models import Volunteer


def get_all_volunteers():
    return Volunteer.query.order_by(Volunteer.display_name.asc()).all()


def get_volunteers_by_name(name):
    search_name = name.strip()

    if not search_name:
        raise ValueError("Name search cannot be empty.")

    return (
        Volunteer.query
        .filter(Volunteer.display_name.ilike(f"%{search_name}%"))
        .order_by(Volunteer.display_name.asc())
        .all()
    )


def create_volunteer(display_name):
    cleaned_name = display_name.strip()

    if not cleaned_name:
        raise ValueError("Volunteer name cannot be empty.")

    volunteer = Volunteer(display_name=cleaned_name)
    db.session.add(volunteer)
    db.session.commit()
    return volunteer