"""Read-only operational attention indicators for the personal prototype."""
import logging
import re
from datetime import datetime, timezone

from . import api_client
from .reporting import _duration

logger = logging.getLogger(__name__)
OPEN_STATUSES = ("pending", "in_progress")
STATUS_LABELS = {"pending": "Pending", "in_progress": "In progress"}
PRIORITIES = ("low", "normal", "high", "urgent")
WAIT_LIMIT = 5
CAPACITY_WARNING_PERCENT = 80


def _rows(data):
    if not isinstance(data, list) or not all(isinstance(row, dict) for row in data):
        raise ValueError("Invalid API list")
    return data


def _created_utc(value):
    if not isinstance(value, str):
        raise ValueError("Invalid creation timestamp")
    created = datetime.fromisoformat(value)
    # Flask stores UTC; SQLite may return UTC timestamps without an offset.
    if created.tzinfo is None:
        created = created.replace(tzinfo=timezone.utc)
    return created.astimezone(timezone.utc)


def request_attention(data, *, now=None):
    """Count open high/urgent requests and rank open requests by creation time."""
    now = now if now is not None else datetime.now(timezone.utc)
    if now.tzinfo is None:
        raise ValueError("Expected timezone-aware clock")
    counts = {p: dict.fromkeys(OPEN_STATUSES, 0) for p in ("urgent", "high")}
    waiting = []
    seen = set()
    for row in _rows(data):
        status = row["status"]
        if status in ("completed", "rejected"):
            continue
        if status not in OPEN_STATUSES:
            raise ValueError("Unknown request status")
        priority = row["operational_priority"]
        reference = row["reference"]
        if priority not in PRIORITIES or not isinstance(reference, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", reference):
            raise ValueError("Invalid request priority or reference")
        if reference in seen:
            raise ValueError("Duplicate request reference")
        seen.add(reference)
        created = _created_utc(row["created_at"])
        # Allow small clock differences without displaying negative waiting times.
        seconds = max(0, (now - created).total_seconds())
        if priority in counts:
            counts[priority][status] += 1
        waiting.append((created, reference, {
            "reference": reference,
            "priority": priority.title(),
            "priority_key": priority,
            "status": STATUS_LABELS[status],
            "waiting": _duration(seconds),
        }))
    waiting.sort(key=lambda item: (item[0], item[1]))
    return {
        "priorities": [
            {"key": p, "label": p.title(), "total": sum(counts[p].values()),
             "pending": counts[p]["pending"], "in_progress": counts[p]["in_progress"]}
            for p in ("urgent", "high")
        ],
        "longest_waiting": [item[2] for item in waiting[:WAIT_LIMIT]],
        "open_count": len(waiting),
    }


def capacity_alerts(data):
    """Return open centres at or above the prototype occupancy threshold."""
    alerts = []
    seen = set()
    for row in _rows(data):
        status = row["status"]
        if status == "closed":
            continue
        if status != "open":
            raise ValueError("Unknown centre status")
        centre_id, name = row["id"], row["name"]
        capacity, free = row["capacity"], row["free_places"]
        if (type(centre_id) is not int or centre_id <= 0 or centre_id in seen
                or not isinstance(name, str) or not name.strip()
                or type(capacity) is not int or capacity < 0
                or type(free) is not int or free > capacity):
            raise ValueError("Invalid centre figures")
        seen.add(centre_id)
        booked = capacity - free
        if free > 0 and booked * 100 < CAPACITY_WARNING_PERCENT * capacity:
            continue
        if free < 0:
            label, severity = "Over capacity", "urgent"
        elif capacity == 0:
            label, severity = "No capacity", "urgent"
        elif free == 0:
            label, severity = "Full", "urgent"
        else:
            label, severity = "Approaching capacity", "high"
        alerts.append({"id": centre_id, "name": name, "capacity": capacity,
                       "free": free, "booked": booked, "label": label,
                       "severity": severity})
    alerts.sort(key=lambda row: (row["severity"] != "urgent", row["free"], row["name"], row["id"]))
    return alerts


def load_request_attention():
    """Keep failures independent from existing analytics and centre alerts."""
    try:
        return request_attention(api_client.get_json("/api/requests/"))
    except (api_client.ApiUnavailable, KeyError, TypeError, ValueError, OverflowError):
        logger.warning("Dashboard request attention unavailable")
        return None


def load_capacity_alerts():
    """Do not present missing or malformed centre data as no alerts."""
    try:
        return capacity_alerts(api_client.get_json("/api/centres/"))
    except (api_client.ApiUnavailable, KeyError, TypeError, ValueError, OverflowError):
        logger.warning("Dashboard capacity alerts unavailable")
        return None
