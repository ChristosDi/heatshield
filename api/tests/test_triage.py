"""Tests for AI triage: the AI suggests, staff decide.

What is tested:
- Staff can ask for an AI suggestion on a request. It is saved as "pending" and the request
  itself does not change, because a suggestion is not a decision.
- If the AI fails, or suggests a category or priority that is not allowed, nothing is saved
  and the API answers 503 so staff carry on by hand.
- Staff can approve, edit or reject a pending suggestion. Only approve and edit change the
  request, and edit saves the staff member's values, not the AI's.
- A suggestion can be decided only once.

How the tests work:
- The fake AI is always used, whatever AI_MODE says in your own .env, so nothing is sent anywhere.
- StubAdapter stands in for the AI when a test needs a broken or unusual answer.
- All descriptions are fictional.

Run from the api/ folder with: python -m pytest tests/test_triage.py
"""
import pytest

from ai_adapter import AiConfigError, AiUnavailable, FakeAdapter, Suggestion
from app.extensions import db
from app.requests.models import SupportRequest
from app.residents.models import Resident
from app.triage import service
from app.triage.models import AiSuggestion

# A description that has a recorded answer in ai_adapter/fixtures/responses.json:
# category cooling_space, priority high.
HOT_FLAT_REQUEST = "My flat is too hot and I have nowhere cool to go this afternoon."


class StubAdapter:
    """Gives one fixed answer, or raises one error, and remembers what it was sent."""

    def __init__(self, answer=None, error=None):
        self.answer = answer
        self.error = error
        self.received = []

    def suggest(self, description):
        self.received.append(description)
        if self.error:
            raise self.error
        return self.answer


def stub_suggestion(**changes):
    """A valid answer, with any field changed for one test."""
    values = {
        "summary": "Resident needs a cool place.",
        "missing_info": ("Address",),
        "medical_advice_flag": False,
        "suggested_category": "cooling_space",
        "suggested_priority": "high",
        "rationale": "The flat is hot and there is nowhere cool to go.",
        "support_option": "Offer a cooling centre place.",
        "source": "fake",
    }
    values.update(changes)
    return Suggestion(**values)


@pytest.fixture
def use_ai(monkeypatch):
    """Make triage use the given stand-in AI for one test."""
    def use(adapter):
        monkeypatch.setattr(service, "get_adapter", lambda: adapter)
        return adapter
    return use


@pytest.fixture(autouse=True)
def fake_ai(monkeypatch):
    """Every test here uses the fake AI, whatever AI_MODE says in your own .env.

    app/config.py loads .env when the app is imported, so AI_MODE=real there would
    otherwise send these fictional descriptions to the real AI service.
    """
    monkeypatch.setenv("AI_MODE", "fake")


@pytest.fixture
def request_ref(app):
    """One stored request with a recorded description. Returns its reference."""
    resident = Resident(display_name="Fictional Resident")
    db.session.add(resident)
    db.session.flush()
    support_request = SupportRequest(
        description=HOT_FLAT_REQUEST,
        category="practical_assistance",
        operational_priority="normal",
        resident_id=resident.id,
    )
    db.session.add(support_request)
    db.session.commit()
    return support_request.reference


def stored_request(reference):
    """Read the request again from the database, not from memory."""
    db.session.expire_all()
    return SupportRequest.query.filter_by(reference=reference).one()


def ask_for_suggestion(client, reference):
    return client.post(f"/api/triage/requests/{reference}/suggestions")


def make_suggestion(client, reference):
    """Ask for a suggestion and return its id."""
    response = ask_for_suggestion(client, reference)
    assert response.status_code == 201
    return response.get_json()["id"]


# --- US08d: the AI suggests ---

def test_a_suggestion_is_saved_as_pending_with_every_field(client, request_ref):
    response = ask_for_suggestion(client, request_ref)

    assert response.status_code == 201
    body = response.get_json()
    assert body["status"] == "pending"
    assert body["request_reference"] == request_ref
    assert body["suggested_category"] == "cooling_space"
    assert body["suggested_priority"] == "high"
    assert body["source"] == "fake"
    for name in ("summary", "rationale", "support_option"):
        assert body[name].strip()
    assert isinstance(body["missing_info"], list)
    assert body["medical_advice_flag"] is False
    assert body["decided_at"] is None
    assert AiSuggestion.query.count() == 1


def test_asking_for_a_suggestion_does_not_change_the_request(client, request_ref):
    ask_for_suggestion(client, request_ref)

    support_request = stored_request(request_ref)
    assert support_request.category == "practical_assistance"
    assert support_request.operational_priority == "normal"


def test_only_the_description_is_sent_to_the_ai(client, request_ref, use_ai):
    """Nothing about the resident goes to the AI, only the request's description."""
    ai = use_ai(StubAdapter(answer=stub_suggestion()))

    ask_for_suggestion(client, request_ref)

    assert ai.received == [HOT_FLAT_REQUEST]


def test_an_unknown_request_gives_404(client):
    response = ask_for_suggestion(client, "HS-DOESNOTEXIST")

    assert response.status_code == 404
    assert AiSuggestion.query.count() == 0


def test_a_second_suggestion_waits_until_the_first_is_decided(client, request_ref):
    make_suggestion(client, request_ref)

    response = ask_for_suggestion(client, request_ref)

    assert response.status_code == 409
    assert AiSuggestion.query.count() == 1


@pytest.mark.parametrize("error", [
    AiUnavailable("The fake AI is set to fail"),
    AiConfigError("AI_API_KEY is missing from .env"),
])
def test_when_the_ai_fails_nothing_is_saved_and_staff_carry_on_by_hand(client, request_ref, use_ai, error):
    use_ai(StubAdapter(error=error))

    response = ask_for_suggestion(client, request_ref)

    assert response.status_code == 503
    assert "by hand" in response.get_json()["message"]
    assert AiSuggestion.query.count() == 0
    assert stored_request(request_ref).category == "practical_assistance"


def test_the_fake_ai_set_to_fail_gives_503(client, request_ref, use_ai):
    use_ai(FakeAdapter(fail=True))

    assert ask_for_suggestion(client, request_ref).status_code == 503


@pytest.mark.parametrize("changes", [
    {"suggested_category": "medical_treatment"},
    {"suggested_priority": "critical"},
    {"suggested_category": "Cooling_Space"},
])
def test_a_value_outside_the_allowed_lists_is_refused(client, request_ref, use_ai, changes):
    use_ai(StubAdapter(answer=stub_suggestion(**changes)))

    response = ask_for_suggestion(client, request_ref)

    assert response.status_code == 503
    assert AiSuggestion.query.count() == 0


@pytest.mark.parametrize("ai", [
    StubAdapter(error=AiUnavailable("timed out")),
    StubAdapter(answer=stub_suggestion(suggested_category="medical_treatment")),
])
def test_the_error_message_never_contains_the_description(client, request_ref, use_ai, ai):
    use_ai(ai)

    response = ask_for_suggestion(client, request_ref)

    assert HOT_FLAT_REQUEST not in response.get_data(as_text=True)


def test_a_requests_suggestions_are_listed_newest_first(client, request_ref):
    first_id = make_suggestion(client, request_ref)
    client.post(f"/api/triage/suggestions/{first_id}/reject")
    second_id = make_suggestion(client, request_ref)

    response = client.get(f"/api/triage/requests/{request_ref}/suggestions")

    assert response.status_code == 200
    assert [item["id"] for item in response.get_json()] == [second_id, first_id]


def test_one_suggestion_can_be_read_by_its_id(client, request_ref):
    suggestion_id = make_suggestion(client, request_ref)

    response = client.get(f"/api/triage/suggestions/{suggestion_id}")

    assert response.status_code == 200
    assert response.get_json()["id"] == suggestion_id


@pytest.mark.parametrize("path", [
    "/api/triage/suggestions/999",
    "/api/triage/requests/HS-DOESNOTEXIST/suggestions",
])
def test_reading_something_that_does_not_exist_gives_404(client, path):
    assert client.get(path).status_code == 404


# --- US08b: staff approve, edit or reject ---

def test_approving_copies_the_ai_values_into_the_request(client, request_ref):
    suggestion_id = make_suggestion(client, request_ref)

    response = client.post(f"/api/triage/suggestions/{suggestion_id}/approve")

    assert response.status_code == 200
    assert response.get_json()["status"] == "approved"
    assert response.get_json()["decided_at"] is not None
    support_request = stored_request(request_ref)
    assert support_request.category == "cooling_space"
    assert support_request.operational_priority == "high"


def test_editing_saves_the_staff_values_not_the_ai_values(client, request_ref):
    suggestion_id = make_suggestion(client, request_ref)

    response = client.post(
        f"/api/triage/suggestions/{suggestion_id}/edit",
        json={"category": "welfare_visit", "operational_priority": "urgent"},
    )

    assert response.status_code == 200
    body = response.get_json()
    assert body["status"] == "edited"
    # The AI's own answer is kept as it was, so it can be evaluated later (US09a).
    assert body["suggested_category"] == "cooling_space"
    assert body["suggested_priority"] == "high"
    support_request = stored_request(request_ref)
    assert support_request.category == "welfare_visit"
    assert support_request.operational_priority == "urgent"


def test_rejecting_leaves_the_request_unchanged(client, request_ref):
    suggestion_id = make_suggestion(client, request_ref)

    response = client.post(f"/api/triage/suggestions/{suggestion_id}/reject")

    assert response.status_code == 200
    assert response.get_json()["status"] == "rejected"
    support_request = stored_request(request_ref)
    assert support_request.category == "practical_assistance"
    assert support_request.operational_priority == "normal"


@pytest.mark.parametrize("body", [
    {"category": "medical_treatment", "operational_priority": "urgent"},
    {"category": "welfare_visit", "operational_priority": "critical"},
    {"category": "welfare_visit"},
    {"operational_priority": "urgent"},
    {},
])
def test_an_invalid_edit_is_refused_and_changes_nothing(client, request_ref, body):
    suggestion_id = make_suggestion(client, request_ref)

    response = client.post(f"/api/triage/suggestions/{suggestion_id}/edit", json=body)

    assert response.status_code == 400
    assert db.session.get(AiSuggestion, suggestion_id).status == "pending"
    assert stored_request(request_ref).category == "practical_assistance"


EDIT_BODY = {"category": "welfare_visit", "operational_priority": "urgent"}
DECISIONS = [("approve", None), ("edit", EDIT_BODY), ("reject", None)]


@pytest.mark.parametrize("first", DECISIONS)
@pytest.mark.parametrize("second", DECISIONS)
def test_a_suggestion_can_be_decided_only_once(client, request_ref, first, second):
    suggestion_id = make_suggestion(client, request_ref)
    client.post(f"/api/triage/suggestions/{suggestion_id}/{first[0]}", json=first[1])
    category_after_first = stored_request(request_ref).category

    response = client.post(f"/api/triage/suggestions/{suggestion_id}/{second[0]}", json=second[1])

    assert response.status_code == 409
    assert stored_request(request_ref).category == category_after_first


@pytest.mark.parametrize("decision, body", DECISIONS)
def test_deciding_an_unknown_suggestion_gives_404(client, decision, body):
    response = client.post(f"/api/triage/suggestions/999/{decision}", json=body)

    assert response.status_code == 404


def test_a_new_suggestion_can_be_asked_for_after_a_decision(client, request_ref):
    suggestion_id = make_suggestion(client, request_ref)
    client.post(f"/api/triage/suggestions/{suggestion_id}/reject")

    assert ask_for_suggestion(client, request_ref).status_code == 201
