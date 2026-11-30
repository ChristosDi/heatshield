"""Audit rules: record who did what and when. Every feature that changes data calls this."""
from ..extensions import db
from .models import AuditEntry


def create_audit_entry(
    action,
    details,
    entity_type,
    entity_id,
    staff_username=None,
    ai_gen=False
):
    entry = AuditEntry(
        action=action,
        details=details,
        entity_type=entity_type,
        entity_id=entity_id,
        staff_username=staff_username,
        ai_gen=ai_gen
    )

    db.session.add(entry)
    db.session.commit()

    return entry


def get_audit_entries():
    return AuditEntry.query.order_by(
        AuditEntry.occurred_at.desc()
    ).all()


def get_audit_entry_by_id(audit_id):
    return db.session.get(AuditEntry, audit_id)


def get_audit_entries_by_staff(username):
    return AuditEntry.query.filter_by(
        staff_username=username
    ).order_by(
        AuditEntry.occurred_at.desc()
    ).all()


def get_audit_entries_by_entity(entity_type, entity_id):
    return AuditEntry.query.filter_by(
        entity_type=entity_type,
        entity_id=entity_id
    ).order_by(
        AuditEntry.occurred_at.desc()
    ).all()