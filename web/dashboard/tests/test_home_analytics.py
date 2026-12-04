"""Phase 9: homepage analytics using fictional API responses."""
import pytest
from django.contrib.auth.models import Group, User
from django.urls import reverse

from dashboard import api_client
from dashboard.home_analytics import status_distribution


@pytest.fixture
def analytics_client(client, db, monkeypatch):
    user = User.objects.create_user("analytics_coordinator")
    user.groups.add(Group.objects.get_or_create(name="coordinator")[0])
    client.force_login(user)
    answers = {
        "/api/reports/request-counts": {"outstanding": 3, "completed": 2, "rejected": 1, "total": 6},
        "/api/reports/summary": {
            "requests_by_area": [{"area_id": 1, "area_name": "Bolton", "count": 6}],
            "requests_by_category": [{"category": "cooling_space", "count": 4}, {"category": "welfare_visit", "count": 2}],
            "cooling_centres": {"total_capacity": 20, "booked_places": 8, "available_places": 12},
            "open_request_waiting_times": {"average_seconds": 5400, "longest_seconds": 90000},
        },
    }

    def get_json(path):
        answer = answers[path]
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(api_client, "get_json", get_json)
    return client, answers


def test_home_analytics_and_drilldown(analytics_client):
    client, _ = analytics_client
    response = client.get(reverse("home"))
    assert response.status_code == 200
    summary = response.context["operational_summary"]
    assert summary["occupancy"]["available"] == 12
    assert summary["average_wait"] == "1 hour 30 minutes"
    assert summary["longest_wait"] == "1 day 1 hour"
    assert summary["categories"][0]["count"] == 4
    assert response.context["status_distribution"]["total"] == 6
    assert b"Operational insights" in response.content
    assert f'{reverse("request_dashboard")}?category=cooling_space'.encode() in response.content
    assert f'{reverse("request_dashboard")}?status=completed'.encode() in response.content


def test_refresh_uses_new_values(analytics_client):
    client, answers = analytics_client
    client.get(reverse("home"))
    answers["/api/reports/summary"]["cooling_centres"].update(booked_places=9, available_places=11)
    response = client.get(reverse("home"))
    assert response.context["operational_summary"]["occupancy"]["available"] == 11


def test_summary_failure_preserves_counts(analytics_client):
    client, answers = analytics_client
    answers["/api/reports/summary"] = api_client.ApiUnavailable("fake outage")
    response = client.get(reverse("home"))
    assert response.status_code == 200
    assert response.context["operational_summary"] is None
    assert response.context["status_distribution"]["total"] == 6
    assert b"Operational summary is currently unavailable" in response.content


def test_counts_failure_preserves_summary(analytics_client):
    client, answers = analytics_client
    answers["/api/reports/request-counts"] = api_client.ApiUnavailable("fake outage")
    response = client.get(reverse("home"))
    assert response.status_code == 200
    assert response.context["status_distribution"] is None
    assert response.context["operational_summary"]["occupancy"]["available"] == 12


def test_empty_analytics(analytics_client):
    client, answers = analytics_client
    answers["/api/reports/request-counts"] = dict.fromkeys(("outstanding", "completed", "rejected", "total"), 0)
    answers["/api/reports/summary"] = {
        "requests_by_area": [], "requests_by_category": [],
        "cooling_centres": {"total_capacity": 0, "booked_places": 0, "available_places": 0},
        "open_request_waiting_times": {"average_seconds": None, "longest_seconds": None},
    }
    response = client.get(reverse("home"))
    assert response.status_code == 200
    assert response.context["status_distribution"]["total"] == 0
    assert b"No open requests" in response.content
    assert b"No open-centre capacity recorded" in response.content
    assert b"Operational summary is currently unavailable" not in response.content


def test_malformed_summary(analytics_client):
    client, answers = analytics_client
    answers["/api/reports/summary"]["cooling_centres"]["available_places"] = 99
    response = client.get(reverse("home"))
    assert response.status_code == 200
    assert response.context["operational_summary"] is None


def test_inconsistent_status_distribution_is_not_charted():
    assert status_distribution({"outstanding": 3, "completed": 2, "rejected": 1, "total": 99}) is None
    assert status_distribution({"outstanding": -1, "completed": 2, "rejected": 1, "total": 2}) is None
