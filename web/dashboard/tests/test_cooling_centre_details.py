
"""Tests for cooling centre details and linked bookings.

All test data is fictional. No live Flask API is required.
"""

import json

import pytest
import requests
from django.contrib.auth.models import User
from django.urls import reverse


@pytest.fixture
def signed_in_client(client, db):
    """A test browser signed in as a fictional staff member."""
    user = User.objects.create_user(
        username="test_worker",
        password="fictional-pass-123",
    )
    client.force_login(user)
    return client


@pytest.fixture
def centre_data():
    """Return fictional cooling centre data from the API."""
    return {
        "id": 1,
        "name": "Test Cooling Centre",
        "location": "Bolton",
        "area_id": 1,
        "status": "open",
        "capacity": 20,
        "free_places": 19,
        "bookings": [
            {
                "id": 1,
                "centre_id": 1,
                "request_id": 10,
                "status": "pending",
            }
        ],
    }


def make_response(data, status_code=200):
    """Create a simulated JSON HTTP response."""
    response = requests.Response()
    response.status_code = status_code
    response._content = json.dumps(data).encode()
    return response


def test_cooling_centre_displays_capacity_and_bookings(
    signed_in_client, centre_data, monkeypatch
):
    """Centre details display capacity, bookings and linked requests."""

    responses = {
        "/api/centres/1": centre_data,
        "/api/areas/": [
            {"id": 1, "name": "Bolton"}
        ],
        "/api/requests/": [
            {
                "id": 10,
                "reference": "HS-TEST001",
                "status": "pending",
            }
        ],
    }

    calls = []

    def fake_get(path, **kwargs):
        calls.append(path)
        return make_response(responses[path])

    monkeypatch.setattr("dashboard.views.get", fake_get)

    response = signed_in_client.get(
        reverse("cooling_centre_details", args=[1])
    )

    assert response.status_code == 200
    assert response.context["centre"]["capacity"] == 20
    assert response.context["centre"]["free_places"] == 19
    assert response.context["booked_places"] == 1

    bookings = response.context["bookings"]

    assert len(bookings) == 1
    assert bookings[0]["id"] == 1
    assert bookings[0]["support_request"]["reference"] == "HS-TEST001"
    assert bookings[0]["support_request"]["status"] == "pending"

    assert b"Test Cooling Centre" in response.content
    assert b"Booked places" in response.content
    assert b"HS-TEST001" in response.content

    assert calls == [
        "/api/centres/1",
        "/api/areas/",
        "/api/requests/",
    ]


def test_cooling_centre_without_bookings(
    signed_in_client, centre_data, monkeypatch
):
    """A centre without bookings displays zero booked places."""

    centre_data["bookings"] = []
    centre_data["free_places"] = 20

    responses = {
        "/api/centres/1": centre_data,
        "/api/areas/": [
            {"id": 1, "name": "Bolton"}
        ],
    }

    calls = []

    def fake_get(path, **kwargs):
        calls.append(path)
        return make_response(responses[path])

    monkeypatch.setattr("dashboard.views.get", fake_get)

    response = signed_in_client.get(
        reverse("cooling_centre_details", args=[1])
    )

    assert response.status_code == 200
    assert response.context["booked_places"] == 0
    assert response.context["centre"]["free_places"] == 20
    assert response.context["bookings"] == []

    assert b"No bookings found" in response.content

    assert calls == [
        "/api/centres/1",
        "/api/areas/",
    ]

def test_available_places_update_after_booking_change(
    signed_in_client, centre_data, monkeypatch
):
    """Reloading the centre displays updated availability from Flask."""

    responses = {
        "/api/centres/1": centre_data,
        "/api/areas/": [
            {"id": 1, "name": "Bolton"}
        ],
        "/api/requests/": [
            {
                "id": 10,
                "reference": "HS-TEST001",
                "status": "pending",
            }
        ],
    }

    def fake_get(path, **kwargs):
        return make_response(responses[path])

    monkeypatch.setattr("dashboard.views.get", fake_get)

    url = reverse("cooling_centre_details", args=[1])

    # Check availability before the booking is cancelled.
    response = signed_in_client.get(url)

    assert response.status_code == 200
    assert response.context["centre"]["free_places"] == 19
    assert response.context["booked_places"] == 1

    # Simulate Flask returning updated booking information.
    centre_data["bookings"][0]["status"] = "cancelled"
    centre_data["free_places"] = 20

    # Reload the page and check the updated availability.
    response = signed_in_client.get(url)

    assert response.status_code == 200
    assert response.context["centre"]["free_places"] == 20
    assert response.context["booked_places"] == 0
    assert response.context["bookings"][0]["status"] == "cancelled"
    assert b"Cancelled" in response.content


def test_cooling_centre_not_found(
    signed_in_client, fake_flask
):
    """Display an appropriate message when a centre does not exist."""

    fake_flask.answer(
        {"message": "Cooling centre not found."},
        status_code=404,
    )

    response = signed_in_client.get(
        reverse("cooling_centre_details", args=[999])
    )

    assert response.status_code == 200
    assert response.context["centre"] is None
    assert response.context["bookings"] == []
    assert b"Cooling centre not found." in response.content


def test_cooling_centre_api_unavailable(
    signed_in_client, fake_flask
):
    """Display an appropriate message when Flask is unavailable."""

    fake_flask.fail_with(
        requests.ConnectionError("Flask API unavailable")
    )

    response = signed_in_client.get(
        reverse("cooling_centre_details", args=[1])
    )

    assert response.status_code == 200
    assert response.context["centre"] is None
    assert response.context["bookings"] == []
    assert (
        b"The cooling centre service is currently unavailable."
        in response.content
    )


def test_bookings_remain_visible_when_requests_api_fails(
    signed_in_client, centre_data, monkeypatch
):
    """Bookings remain visible if linked requests cannot be retrieved."""

    def fake_get(path, **kwargs):
        if path == "/api/centres/1":
            return make_response(centre_data)

        if path == "/api/areas/":
            return make_response([
                {"id": 1, "name": "Bolton"}
            ])

        if path == "/api/requests/":
            raise requests.ConnectionError(
                "Support requests API unavailable"
            )

        pytest.fail(f"Unexpected API call: {path}")

    monkeypatch.setattr("dashboard.views.get", fake_get)

    response = signed_in_client.get(
        reverse("cooling_centre_details", args=[1])
    )

    assert response.status_code == 200
    assert len(response.context["bookings"]) == 1
    assert response.context["booked_places"] == 1

    assert (
        b"Could not retrieve the linked support request details."
        in response.content
    )

    assert b"Booking #1" in response.content
    assert b"Unavailable" in response.content
    assert b"No bookings found" not in response.content
    