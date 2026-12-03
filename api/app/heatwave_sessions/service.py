from ..extensions import db
from .models import HeatwaveSession


def get_heatwave_sessions():
    return HeatwaveSession.query.order_by(
        HeatwaveSession.starts_at.asc()
    ).all()


def get_heatwave_session(session_id):
    return db.session.get(HeatwaveSession, session_id)


def create_heatwave_session(data):
    session = HeatwaveSession(**data)
    db.session.add(session)
    db.session.commit()
    return session


def update_heatwave_session(session, data):
    # Combine existing values with the submitted changes, then validate
    # the complete time range (including when only one time is updated).
    starts_at = data.get("starts_at", session.starts_at)
    ends_at = data.get("ends_at", session.ends_at)

    if ends_at <= starts_at:
        raise ValueError("ends_at must be later than starts_at.")

    for field, value in data.items():
        setattr(session, field, value)

    db.session.commit()
    return session