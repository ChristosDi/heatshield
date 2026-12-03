"""Test US12 using the PR #19 contract and fictional centre records."""
import json
from unittest.mock import Mock
from urllib.parse import urlsplit

import pytest
import requests
from django.contrib.auth.models import Group, User
from django.urls import reverse

SUMMARY_PATH = "/api/reports/summary"
CENTRES_PATH = "/api/centres/"


@pytest.fixture
def staff_client(client, db):
    user = User.objects.create_user("report_coordinator")
    user.groups.add(Group.objects.get_or_create(name="coordinator")[0])
    client.force_login(user)
    return client


@pytest.fixture
def api(monkeypatch):
    answers = {
        SUMMARY_PATH: (200, {
            "requests_by_area": [{"area_id": 1, "area_name": "Bolton", "count": 4}],
            "requests_by_category": [{"category": "cooling_space", "count": 4}],
            "cooling_centres": {"total_capacity": 20, "booked_places": 8, "available_places": 12},
            "open_request_waiting_times": {"average_seconds": 5400, "longest_seconds": 90000},
        }),
        CENTRES_PATH: (200, [
            {"id": 1, "name": "Test Central", "status": "open", "capacity": 20, "free_places": 12},
            {"id": 2, "name": "Test North", "status": "closed", "capacity": 10, "free_places": 9},
        ]),
    }

    def respond(method, url, **kwargs):
        assert method.upper() == "GET"
        status, data = answers[urlsplit(url).path]
        response = requests.Response()
        response.status_code = status
        response.url = url
        response._content = json.dumps(data).encode()
        return response

    transport = Mock(side_effect=respond)
    monkeypatch.setattr(requests.Session, "request", transport)
    return answers, transport


def test_report_figures(staff_client, api):
    response = staff_client.get(reverse("reports"))
    assert response.status_code == 200
    summary = response.context["summary"]
    assert summary["areas"] == [{"name": "Bolton", "count": 4}]
    assert summary["categories"] == [{"name": "Cooling space", "count": 4}]
    assert summary["occupancy"]["booked"] == 8
    assert summary["occupancy"]["capacity"] == 20
    assert summary["occupancy"]["percentage"] == 40
    assert summary["average_wait"] == "1 hour 30 minutes"
    assert summary["longest_wait"] == "1 day 1 hour"
    for text in (b"Bolton", b"Cooling space", b"1 hour 30 minutes", b"1 day 1 hour", b"40% occupied"):
        assert text in response.content
    assert [urlsplit(call.kwargs["url"]).path for call in api[1].call_args_list] == [SUMMARY_PATH, CENTRES_PATH]


def test_each_centre_including_closed(staff_client, api):
    response = staff_client.get(reverse("reports"))
    centres = response.context["centres"]
    assert [(c["name"], c["booked"], c["capacity"]) for c in centres] == [
        ("Test Central", 8, 20), ("Test North", 1, 10),
    ]
    assert b"Closed or unavailable" in response.content
    assert b"Test North" in response.content


def test_empty_data_and_no_open_requests(staff_client, api):
    answers, _ = api
    answers[SUMMARY_PATH] = (200, {
        "requests_by_area": [], "requests_by_category": [],
        "cooling_centres": {"total_capacity": 0, "booked_places": 0, "available_places": 0},
        "open_request_waiting_times": {"average_seconds": None, "longest_seconds": None},
    })
    answers[CENTRES_PATH] = (200, [])
    response = staff_client.get(reverse("reports"))
    assert response.status_code == 200
    assert response.context["summary"]["average_wait"] == "No open requests"
    assert response.context["summary"]["occupancy"]["percentage"] is None
    assert b"No cooling centres recorded" in response.content
    assert b"No requests recorded" in response.content


@pytest.mark.parametrize("status,body", [(503, {}), (401, {}), (200, {}), (200, [])])
def test_summary_failure_preserves_centres(staff_client, api, status, body):
    api[0][SUMMARY_PATH] = (status, body)
    response = staff_client.get(reverse("reports"))
    assert response.status_code == 200
    assert response.context["summary_error"] is True
    assert b"Report summary is currently unavailable" in response.content
    assert b"Test Central" in response.content


def test_centres_failure_preserves_summary(staff_client, api):
    api[0][CENTRES_PATH] = (503, {})
    response = staff_client.get(reverse("reports"))
    assert response.context["centres_error"] is True
    assert b"Individual centre occupancy is currently unavailable" in response.content
    assert b"Bolton" in response.content


def test_reports_requires_sign_in(client, db, api):
    response = client.get(reverse("reports"))
    assert response.status_code == 302
    api[1].assert_not_called()


def test_home_links_to_reports(staff_client, fake_flask):
    fake_flask.answer({"outstanding": 1, "completed": 0, "rejected": 0, "total": 1})
    response = staff_client.get(reverse("home"))
    assert response.status_code == 200
    assert f'href="{reverse("reports")}"'.encode() in response.content
