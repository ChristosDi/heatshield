"""Display reporting figures returned by Flask; do not query its database."""
import logging
import math

from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.views.decorators.http import require_safe

from . import api_client
from .constants import CATEGORIES

logger = logging.getLogger(__name__)


def _count(value):
    if type(value) is not int or value < 0:
        raise ValueError("Invalid count")
    return value


def _rows(value):
    if not isinstance(value, list) or not all(isinstance(row, dict) for row in value):
        raise ValueError("Invalid report rows")
    return value


def _text(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Invalid report label")
    return value


def _duration(seconds):
    """Convert API seconds to a readable duration, preserving missing values."""
    if seconds is None:
        return "No open requests"
    if type(seconds) not in (int, float) or not math.isfinite(seconds) or seconds < 0:
        raise ValueError("Invalid waiting time")
    if 0 < seconds < 60:
        return "Less than 1 minute"
    days, remainder = divmod(int(seconds) // 60, 1440)
    hours, minutes = divmod(remainder, 60)
    parts = []
    for amount, unit in ((days, "day"), (hours, "hour"), (minutes, "minute")):
        if amount:
            parts.append(f"{amount} {unit}{'s' if amount != 1 else ''}")
    return " ".join(parts) or "0 minutes"


def _occupancy(capacity, booked, available):
    """Prepare presentation values, without hiding any over-capacity figures."""
    capacity = _count(capacity)
    booked = _count(booked)
    if type(available) is not int or available != capacity - booked:
        raise ValueError("Inconsistent capacity figures")
    percentage = round(booked * 100 / capacity) if capacity else None
    return {
        "capacity": capacity, "booked": booked, "available": available,
        "percentage": percentage,
        "bar_width": min(percentage, 100) if percentage is not None else 0,
        "over_capacity": booked > capacity,
    }


def _summary(data):
    labels = dict(CATEGORIES)
    areas = [
        {"name": _text(row["area_name"]) if row["area_name"] is not None else "Unassigned area",
         "count": _count(row["count"])}
        for row in _rows(data["requests_by_area"])
    ]
    categories = [
        {"name": labels.get(_text(row["category"]), row["category"]),
         "count": _count(row["count"])}
        for row in _rows(data["requests_by_category"])
    ]
    centres = data["cooling_centres"]
    waiting = data["open_request_waiting_times"]
    return {
        "areas": areas,
        "categories": categories,
        "occupancy": _occupancy(centres["total_capacity"], centres["booked_places"], centres["available_places"]),
        "average_wait": _duration(waiting["average_seconds"]),
        "longest_wait": _duration(waiting["longest_seconds"]),
    }


def _centre_rows(data):
    centres = []
    for row in _rows(data):
        capacity = _count(row["capacity"])
        free = row["free_places"]
        if type(free) is not int:
            raise ValueError("Invalid free places")
        centres.append({
            "name": _text(row["name"]),
            "status": _text(row["status"]),
            **_occupancy(capacity, capacity - free, free),
        })
    return centres


@login_required
@require_safe
def reports(request):
    """Show demand, centre occupancy and open-request waiting times."""
    summary = None
    centres = []
    summary_error = False
    centres_error = False
    try:
        summary = _summary(api_client.get_json("/api/reports/summary"))
    except (api_client.ApiUnavailable, KeyError, TypeError, ValueError, OverflowError):
        logger.warning("Report summary unavailable", exc_info=True)
        summary_error = True

    # Keep individual centre figures available even if the summary fails.
    try:
        centres = _centre_rows(api_client.get_json("/api/centres/"))
    except (api_client.ApiUnavailable, KeyError, TypeError, ValueError, OverflowError):
        logger.warning("Centre occupancy unavailable", exc_info=True)
        centres_error = True

    return render(request, "dashboard/reports.html", {
        "summary": summary,
        "centres": centres,
        "summary_error": summary_error,
        "centres_error": centres_error,
    })
