"""Read-only geographical presentation for the personal HeatShield prototype."""
import logging
from collections import Counter
from urllib.parse import urlencode

from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.urls import reverse
from django.views.decorators.http import require_safe

from . import api_client
from .home_attention import CAPACITY_WARNING_PERCENT, OPEN_STATUSES, PRIORITIES, capacity_alerts

logger = logging.getLogger(__name__)
# Illustrative positions only: not geocoded addresses or verified facilities.
AREA_POINTS = {"bolton": [53.578, -2.430], "farnworth": [53.548, -2.398]}
CENTRE_POINTS = {
    ("bolton", "heatshield central"): [53.575, -2.440],
    ("bolton", "heatshield north"): [53.588, -2.425],
    ("farnworth", "heatshield community"): [53.551, -2.390],
}


def rows(data):
    if not isinstance(data, list) or not all(isinstance(row, dict) for row in data):
        raise ValueError("Invalid API list")
    return data


def positive_id(value):
    if type(value) is not int or value <= 0:
        raise ValueError("Invalid identifier")
    return value


def area_id(value):
    return None if value is None else positive_id(value)


def name(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Invalid name")
    return value.strip()


def areas_from(data):
    result = {}
    for row in rows(data):
        key = positive_id(row["id"])
        if key in result:
            raise ValueError("Duplicate area")
        result[key] = name(row["name"])
    return result


def requests_from(data):
    """Keep only the fields required for aggregation; never return resident data."""
    result, seen = [], set()
    for row in rows(data):
        ref = name(row["reference"])
        status, priority = row["status"], row["operational_priority"]
        if ref in seen or status not in (*OPEN_STATUSES, "completed", "rejected") or priority not in PRIORITIES:
            raise ValueError("Invalid or duplicate request")
        seen.add(ref)
        result.append({"area_id": area_id(row["area_id"]), "status": status, "priority": priority})
    return result


def centres_from(data):
    result, seen = [], set()
    for row in rows(data):
        key = positive_id(row["id"])
        capacity, free, status = row["capacity"], row["free_places"], row["status"]
        if (key in seen or status not in ("open", "closed") or type(capacity) is not int
                or capacity < 0 or type(free) is not int or free > capacity):
            raise ValueError("Invalid centre figures")
        seen.add(key)
        clean = {"id": key, "name": name(row["name"]), "area_id": area_id(row["area_id"]),
                 "capacity": capacity, "free_places": free, "status": status}
        alerts = capacity_alerts([clean])
        label, colour = ("Closed", "closed") if status == "closed" else ("Open", "open")
        if alerts:
            label = alerts[0]["label"]
            colour = "full" if alerts[0]["severity"] == "urgent" else "near"
        clean.update(label=label, colour=colour, bookable=max(0, free) if status == "open" else 0)
        result.append(clean)
    return result


def load(path, validator):
    try:
        return validator(api_client.get_json(path))
    except (api_client.ApiUnavailable, KeyError, TypeError, ValueError, OverflowError):
        logger.warning("Geographical overview data unavailable: %s", path)
        return None


def aggregate(areas, requests, centres, selected=None):
    """Return selected totals and area rows, preserving unavailable vs zero."""
    if selected is not None and (areas is None or selected not in areas):
        raise ValueError("Unknown selected area")
    req = None if requests is None else [r for r in requests if selected is None or r["area_id"] == selected]
    cen = None if centres is None else [c for c in centres if selected is None or c["area_id"] == selected]
    totals = {
        "outstanding": None if req is None else sum(r["status"] in OPEN_STATUSES for r in req),
        "urgent": None if req is None else sum(r["status"] in OPEN_STATUSES and r["priority"] == "urgent" for r in req),
        "open_centres": None if cen is None else sum(c["status"] == "open" for c in cen),
        "available": None if cen is None else sum(c["bookable"] for c in cen),
    }
    result = []
    if areas is not None:
        keys = [selected] if selected is not None else sorted(areas, key=lambda k: (areas[k].casefold(), k))
        unknown = any(r["area_id"] not in areas for r in (req or []) + (cen or []))
        if selected is None and unknown:
            keys.append(None)
        def matches(row, key):
            return row["area_id"] not in areas if key is None else row["area_id"] == key
        for key in keys:
            label = areas[key] if key is not None else "Unassigned / unknown area"
            ar = None if req is None else [r for r in req if matches(r, key)]
            ac = None if cen is None else [c for c in cen if matches(c, key)]
            counts = Counter(r["status"] for r in ar or [])
            result.append({
                "id": key, "name": label, "point": AREA_POINTS.get(label.casefold()),
                "total": None if ar is None else len(ar),
                "outstanding": None if ar is None else sum(counts[s] for s in OPEN_STATUSES),
                "urgent": None if ar is None else sum(r["status"] in OPEN_STATUSES and r["priority"] == "urgent" for r in ar),
                "open_centres": None if ac is None else sum(c["status"] == "open" for c in ac),
                "available": None if ac is None else sum(c["bookable"] for c in ac),
            })
    display_centres = []
    for c in cen or []:
        label = (areas or {}).get(c["area_id"], "Unknown area")
        display_centres.append({**c, "area_name": label,
            "point": CENTRE_POINTS.get((label.casefold(), c["name"].casefold()))})
    return totals, result, sorted(display_centres, key=lambda c: (c["area_name"], c["name"], c["id"]))


def request_url(area, **filters):
    return reverse("request_dashboard") + "?" + urlencode({"area_id": area, **filters})


@login_required
@require_safe
def overview(request):
    areas = load("/api/areas/", areas_from)
    requests = load("/api/requests/", requests_from)
    centres = load("/api/centres/", centres_from)
    selected = None
    filter_error = None
    raw = request.GET.get("area_id", "")
    if raw:
        try:
            selected = int(raw)
            if areas is None or selected not in areas:
                raise ValueError("Unknown area")
        except ValueError:
            selected = None
            filter_error = "The selected area is unavailable. Showing all areas instead."
    totals, area_rows, centre_rows = aggregate(areas, requests, centres, selected)
    for row in area_rows:
        if row["id"] is not None:
            row["url"] = request_url(row["id"])
    for row in centre_rows:
        row["url"] = reverse("cooling_centre_details", args=[row["id"]])
    # Explicit allowlist: no request references, names, addresses or descriptions.
    map_data = {
        "areas": [{k: r[k] for k in ("name", "point", "outstanding", "urgent", "available", "url")}
                  for r in area_rows if r["point"] and r["id"] is not None],
        "centres": [{k: c[k] for k in ("name", "point", "label", "colour", "capacity", "bookable", "url")}
                    for c in centre_rows if c["point"]],
    }
    return render(request, "dashboard/geography.html", {
        "totals": totals, "area_rows": area_rows, "centre_rows": centre_rows,
        "area_choices": sorted((areas or {}).items(), key=lambda item: item[1].casefold()),
        "selected": selected, "filter_error": filter_error,
        "areas_unavailable": areas is None, "requests_unavailable": requests is None,
        "centres_unavailable": centres is None, "map_data": map_data,
        "has_map": bool(map_data["areas"] or map_data["centres"]),
        "warning_percent": CAPACITY_WARNING_PERCENT,
    })
