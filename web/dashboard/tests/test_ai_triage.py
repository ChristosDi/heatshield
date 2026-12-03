"""Django AI triage tests using fictional data and a mocked Flask transport."""
import json
from unittest.mock import Mock

import pytest
import requests
from django.contrib.auth.models import Group, User
from django.urls import reverse

REFERENCE = "HS-TEST123"
REQUEST_PATH = f"/api/requests/{REFERENCE}"
LIST_PATH = f"/api/triage/requests/{REFERENCE}/suggestions"
SUGGESTION_PATH = "/api/triage/suggestions/1"
REQUEST = {
    "id": 1, "reference": REFERENCE, "description": "Fictional resident needs a cool space.",
    "category": "practical_assistance", "operational_priority": "normal",
    "status": "pending", "created_at": "2026-12-02T20:00:00",
}
SUGGESTION = {
    "id": 1, "request_id": 1, "request_reference": REFERENCE,
    "status": "pending", "source": "fake", "summary": "A cool space is needed.",
    "missing_info": ["Can the resident travel?"], "medical_advice_flag": False,
    "suggested_category": "cooling_space", "suggested_priority": "high",
    "rationale": "A fictional rationale.", "support_option": "Offer a cool space.",
}


@pytest.fixture
def staff_client(client, db):
    user = User.objects.create_user("triage_coordinator", password="fictional-password")
    user.groups.add(Group.objects.get_or_create(name="coordinator")[0])
    client.force_login(user)
    return client


@pytest.fixture
def api(monkeypatch):
    """Return independently configurable responses for each API endpoint."""
    from urllib.parse import urlsplit

    answers = {
        ("GET", REQUEST_PATH): (200, REQUEST),
        ("GET", LIST_PATH): (200, [SUGGESTION]),
        ("GET", SUGGESTION_PATH): (200, SUGGESTION),
        ("POST", LIST_PATH): (201, SUGGESTION),
    }

    def respond(method, url, **kwargs):
        path = urlsplit(url).path
        status, data = answers[(method.upper(), path)]
        response = requests.Response()
        response.status_code = status
        response.url = url
        response._content = json.dumps(data).encode()
        return response

    transport = Mock(side_effect=respond)
    monkeypatch.setattr(requests.Session, "request", transport)
    return answers, transport


def detail_url():
    return reverse("request_detail", args=[REFERENCE])


def decision_url(action):
    return reverse("ai_decide", args=[REFERENCE, 1, action])


def test_pending_suggestion_display(staff_client, api):
    response = staff_client.get(detail_url())
    assert response.status_code == 200
    assert response.context["support_request"]["category"] == "practical_assistance"
    assert response.context["ai_suggestion"]["suggested_category"] == "cooling_space"
    for text in (b"Confirmed request", b"AI suggestion - not confirmed", b"Mock",
                 b"A cool space is needed.", b"Can the resident travel?", b"Approve", b"Reject"):
        assert text in response.content


def test_no_suggestion(staff_client, api):
    api[0][("GET", LIST_PATH)] = (200, [])
    response = staff_client.get(detail_url())
    assert b"Generate AI suggestion" in response.content
    assert response.context["ai_suggestion"] is None


@pytest.mark.parametrize("status,body", [(503, {}), (200, {"unexpected": True})])
def test_ai_failure_preserves_request(staff_client, api, status, body):
    api[0][("GET", LIST_PATH)] = (status, body)
    response = staff_client.get(detail_url())
    assert response.status_code == 200
    assert b"Triage this request by hand" in response.content
    assert b"Fictional resident needs a cool space." in response.content
    assert b"Edit request manually" in response.content


def test_ai_text_is_escaped(staff_client, api):
    api[0][("GET", LIST_PATH)] = (200, [{**SUGGESTION, "summary": "<script>alert(1)</script>"}])
    response = staff_client.get(detail_url())
    assert b"&lt;script&gt;alert(1)&lt;/script&gt;" in response.content
    assert b"<script>alert(1)</script>" not in response.content


def test_generation_uses_longer_timeout(staff_client, api):
    response = staff_client.post(reverse("ai_generate", args=[REFERENCE]))
    assert response.status_code == 302
    call = api[1].call_args
    assert call.kwargs["method"].upper() == "POST"
    assert call.kwargs["url"].endswith(LIST_PATH)
    assert call.kwargs["timeout"] == 15


@pytest.mark.parametrize("status,expected", [(503, b"Triage this request by hand"), (409, b"A pending suggestion already exists")])
def test_generation_errors(staff_client, api, status, expected):
    api[0][("POST", LIST_PATH)] = (status, {})
    response = staff_client.post(reverse("ai_generate", args=[REFERENCE]), follow=True)
    assert expected in response.content


@pytest.mark.parametrize("action,payload", [
    ("approve", {}),
    ("edit", {"category": "welfare_visit", "operational_priority": "normal"}),
    ("reject", {}),
])
def test_review_actions(staff_client, api, action, payload):
    api[0][("POST", f"{SUGGESTION_PATH}/{action}")] = (200, {**SUGGESTION, "status": "decided"})
    response = staff_client.post(decision_url(action), payload)
    assert response.status_code == 302
    call = api[1].call_args
    assert call.kwargs["method"].upper() == "POST"
    assert call.kwargs["url"].endswith(f"{SUGGESTION_PATH}/{action}")
    assert call.kwargs.get("json") == (payload if action == "edit" else None)


def test_invalid_edit_does_not_call_flask(staff_client, api):
    response = staff_client.post(decision_url("edit"), {"category": "invalid", "operational_priority": "high"})
    assert response.status_code == 302
    api[1].assert_not_called()


def test_suggestion_from_another_request_cannot_be_decided(staff_client, api):
    api[0][("GET", SUGGESTION_PATH)] = (200, {**SUGGESTION, "request_reference": "HS-OTHER"})
    response = staff_client.post(decision_url("approve"))
    assert response.status_code == 302
    assert api[1].call_count == 1
    assert api[1].call_args.kwargs["method"].upper() == "GET"


def test_flagged_suggestion_is_hidden_and_cannot_be_approved(staff_client, api):
    flagged = {**SUGGESTION, "medical_advice_flag": True, "summary": "Unsafe fictional text"}
    api[0][("GET", LIST_PATH)] = (200, [flagged])
    api[0][("GET", SUGGESTION_PATH)] = (200, flagged)
    response = staff_client.get(detail_url())
    assert b"may contain medical advice" in response.content
    assert b"Unsafe fictional text" not in response.content
    assert b">Approve</button>" not in response.content
    api[1].reset_mock()
    assert staff_client.post(decision_url("approve")).status_code == 302
    assert api[1].call_count == 1
    assert api[1].call_args.kwargs["method"].upper() == "GET"


def test_support_worker_cannot_decide(client, db, api):
    user = User.objects.create_user("triage_worker", password="fictional-password")
    user.groups.add(Group.objects.get_or_create(name="support_worker")[0])
    client.force_login(user)
    response = client.post(decision_url("approve"))
    assert response.status_code == 403
    api[1].assert_not_called()


def test_decided_suggestion_cannot_be_decided_again(staff_client, api):
    api[0][("GET", SUGGESTION_PATH)] = (200, {**SUGGESTION, "status": "approved"})
    response = staff_client.post(decision_url("approve"))
    assert response.status_code == 302
    assert api[1].call_count == 1


def test_review_get_is_not_allowed(staff_client, api):
    assert staff_client.get(decision_url("approve")).status_code == 405
    api[1].assert_not_called()
