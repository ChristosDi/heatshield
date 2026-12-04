"""Phase 10: attention indicators and independent API failure handling."""
from datetime import datetime, timezone

import pytest
from django.contrib.auth.models import Group, User
from django.urls import reverse

from dashboard import api_client
from dashboard.home_attention import request_attention, capacity_alerts

NOW = datetime(2026, 12, 4, 12, tzinfo=timezone.utc)


def request_row(ref, priority="normal", status="pending", created="2026-12-01T12:00:00"):
    return {"reference": ref, "operational_priority": priority, "status": status, "created_at": created}


def centre_row(centre_id, capacity, free, status="open"):
    return {"id": centre_id, "name": f"Test centre {centre_id}", "capacity": capacity, "free_places": free, "status": status}


def test_open_priority_counts_exclude_resolved():
    result = request_attention([
        request_row("HS-1", "urgent"), request_row("HS-2", "urgent", "in_progress"),
        request_row("HS-3", "urgent", "completed"), request_row("HS-4", "high", "rejected"),
        request_row("HS-5", "high"), request_row("HS-6", "low"),
    ], now=NOW)
    assert [(p["total"], p["pending"], p["in_progress"]) for p in result["priorities"]] == [(2, 1, 1), (1, 1, 0)]
    assert result["open_count"] == 4


def test_waiting_order_timezone_and_limit():
    rows = [request_row(f"HS-{i}", created=f"2026-12-0{i}T00:00:00") for i in (1, 2, 3, 4)]
    rows += [request_row("HS-A", created="2026-12-01T01:00:00+02:00"),
             request_row("HS-B", created="2026-12-01T00:00:00Z"),
             request_row("HS-OLD", status="completed", created="2020-01-01T00:00:00")]
    result = request_attention(rows, now=NOW)
    assert [r["reference"] for r in result["longest_waiting"]] == ["HS-A", "HS-1", "HS-B", "HS-2", "HS-3"]
    assert result["longest_waiting"][0]["waiting"] == "3 days 13 hours"


def test_capacity_threshold_and_closed_exclusion():
    rows = [centre_row(1, 100, 21), centre_row(2, 100, 20), centre_row(3, 20, 0),
            centre_row(4, 10, 0, "closed"), centre_row(5, 10, -1), centre_row(6, 0, 0)]
    alerts = capacity_alerts(rows)
    assert {r["id"]: r["label"] for r in alerts} == {2: "Approaching capacity", 3: "Full", 5: "Over capacity", 6: "No capacity"}
    assert alerts[-1]["id"] == 2


def test_empty_data():
    result = request_attention([], now=NOW)
    assert result["open_count"] == 0
    assert result["longest_waiting"] == []
    assert all(p["total"] == 0 for p in result["priorities"])
    assert capacity_alerts([]) == []


@pytest.mark.parametrize("rows", [None, {}, [request_row("HS-1", created="bad")], [request_row("HS-1", status="unknown")], [request_row("HS-1"), request_row("HS-1")]])
def test_malformed_requests_rejected(rows):
    with pytest.raises((ValueError, KeyError, TypeError)):
        request_attention(rows, now=NOW)


@pytest.mark.parametrize("rows", [None, [centre_row(1, 10, 11)], [centre_row(1, 10, True)]])
def test_malformed_centres_rejected(rows):
    with pytest.raises((ValueError, KeyError, TypeError)):
        capacity_alerts(rows)


@pytest.fixture
def attention_client(client, db, monkeypatch):
    user = User.objects.create_user("attention_coordinator")
    user.groups.add(Group.objects.get_or_create(name="coordinator")[0])
    client.force_login(user)
    answers = {
        "/api/reports/request-counts": {"outstanding": 1, "completed": 0, "rejected": 0, "total": 1},
        "/api/reports/summary": {
            "requests_by_area": [], "requests_by_category": [],
            "cooling_centres": {"total_capacity": 10, "booked_places": 8, "available_places": 2},
            "open_request_waiting_times": {"average_seconds": 60, "longest_seconds": 60},
        },
        "/api/requests/": [request_row("HS-TEST", "urgent")],
        "/api/centres/": [centre_row(1, 10, 2)],
    }

    def get_json(path):
        answer = answers[path]
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(api_client, "get_json", get_json)
    return client, answers


def test_home_attention_links(attention_client):
    client, _ = attention_client
    response = client.get(reverse("home"))
    assert response.status_code == 200
    assert response.context["request_attention"]["priorities"][0]["total"] == 1
    assert b"Attention required" in response.content
    assert f'{reverse("request_dashboard")}?priority=urgent&amp;status=pending'.encode() in response.content
    assert f'{reverse("request_dashboard")}?priority=high&amp;status=in_progress'.encode() in response.content
    assert reverse("request_detail", args=["HS-TEST"]).encode() in response.content
    assert reverse("cooling_centre_details", args=[1]).encode() in response.content


def test_request_failure_preserves_other_data(attention_client):
    client, answers = attention_client
    answers["/api/requests/"] = api_client.ApiUnavailable("fake outage")
    response = client.get(reverse("home"))
    assert response.status_code == 200
    assert response.context["request_attention"] is None
    assert response.context["capacity_alerts"][0]["id"] == 1
    assert response.context["operational_summary"] is not None
    assert b"Request attention indicators are currently unavailable" in response.content


def test_centre_failure_preserves_requests(attention_client):
    client, answers = attention_client
    answers["/api/centres/"] = {"unexpected": True}
    response = client.get(reverse("home"))
    assert response.status_code == 200
    assert response.context["capacity_alerts"] is None
    assert response.context["request_attention"]["open_count"] == 1
    assert b"Capacity alerts are currently unavailable" in response.content
    assert b"No open centres approaching full capacity" not in response.content


def test_refresh_and_empty_states(attention_client):
    client, answers = attention_client
    assert client.get(reverse("home")).context["request_attention"]["open_count"] == 1
    answers["/api/requests/"] = []
    answers["/api/centres/"] = []
    response = client.get(reverse("home"))
    assert response.status_code == 200
    assert response.context["request_attention"]["open_count"] == 0
    assert b"No outstanding requests" in response.content
    assert b"No open centres approaching full capacity" in response.content
