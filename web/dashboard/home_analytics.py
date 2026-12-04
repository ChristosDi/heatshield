"""Presentation-only analytics for the staff homepage."""
import logging

from . import api_client
from .constants import CATEGORIES
from .reporting import _summary

logger = logging.getLogger(__name__)


def status_distribution(counts):
    """Return chart values only when the four counts are consistent."""
    names = ("outstanding", "completed", "rejected", "total")
    if not isinstance(counts, dict) or any(
        type(counts.get(name)) is not int or counts[name] < 0 for name in names
    ):
        return None
    total = counts["total"]
    if sum(counts[name] for name in names[:3]) != total:
        return None
    return {
        "total": total,
        "outstanding_end": round(100 * counts["outstanding"] / total) if total else 0,
        "completed_end": round(100 * (counts["outstanding"] + counts["completed"]) / total) if total else 0,
        "rows": [
            {"label": label, "count": counts[key], "colour": key, "filter": status}
            for key, label, status in (
                ("outstanding", "Outstanding", ""),
                ("completed", "Completed", "completed"),
                ("rejected", "Rejected", "rejected"),
            )
        ],
    }


def load_summary():
    """Reuse the reporting validation and duration formatting on the homepage."""
    try:
        data = api_client.get_json("/api/reports/summary")
        summary = _summary(data)
        # Use raw category keys for links, never the human-readable labels.
        known_categories = dict(CATEGORIES)
        rows = []
        for raw, row in zip(data["requests_by_category"], summary["categories"]):
            key = raw["category"]
            rows.append({**row, "filter": key if key in known_categories else ""})
        summary["categories"] = sorted(rows, key=lambda row: (-row["count"], row["name"]))
        summary["category_max"] = max((row["count"] for row in rows), default=0) or 1
        return summary
    except (api_client.ApiUnavailable, KeyError, TypeError, ValueError, OverflowError):
        logger.warning("Homepage operational summary unavailable", exc_info=True)
        return None
