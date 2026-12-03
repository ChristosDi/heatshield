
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
                "category": "cooling_space",
            }
        ],
        "/api/bookings/": [
            {
                "id": 1,
                "centre_id": 1,
                "request_id": 10,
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
    "/api/bookings/",
]


def test_cooling_centre_without_bookings(
    signed_in_client, centre_data, monkeypatch
):
    """A centre without bookings can still offer booking creation."""

    centre_data["bookings"] = []
    centre_data["free_places"] = 20

    responses = {
        "/api/centres/1": centre_data,
        "/api/areas/": [
            {"id": 1, "name": "Bolton"}
        ],
        "/api/requests/": [
            {
                "id": 11,
                "reference": "HS-TEST002",
                "status": "pending",
                "category": "cooling_space",
            },
            {
                "id": 12,
                "reference": "HS-TEST003",
                "status": "completed",
                "category": "cooling_space",
            },
            {
                "id": 13,
                "reference": "HS-TEST004",
                "status": "pending",
                "category": "welfare_visit",
            },
        ],
        "/api/bookings/": [],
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

    available = response.context["available_requests"]

    assert len(available) == 1
    assert available[0]["id"] == 11

    assert b"No bookings found" in response.content
    assert b"Create Booking" in response.content
    assert b"HS-TEST002" in response.content
    assert b"HS-TEST003" not in response.content
    assert b"HS-TEST004" not in response.content

    assert calls == [
        "/api/centres/1",
        "/api/areas/",
        "/api/requests/",
        "/api/bookings/",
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
                "category": "cooling_space",
            }
        ],
    }

    def fake_get(path, **kwargs):
        if path == "/api/bookings/":
            return make_response(centre_data["bookings"])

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


def test_update_linked_request_status(
    signed_in_client, centre_data, monkeypatch
):
    """Verify that staff can update a linked support request's status."""

    patch_calls = []

    def fake_get(path, **kwargs):
        assert path == "/api/centres/1"
        return make_response(centre_data)

    def fake_patch(path, **kwargs):
        patch_calls.append({
            "path": path,
            "data": kwargs.get("json"),
        })

        return make_response({
            "id": 10,
            "status": "in_progress",
        })

    monkeypatch.setattr("dashboard.views.get", fake_get)
    monkeypatch.setattr("dashboard.views.patch", fake_patch)

    response = signed_in_client.post(
        reverse(
            "cooling_centre_update_request_status",
            args=[1, 1],
        ),
        {"status": "in_progress"},
    )

    assert response.status_code == 302

    assert response.url == reverse(
        "cooling_centre_details",
        args=[1],
    )

    assert patch_calls == [
        {
            "path": "/api/requests/id/10",
            "data": {"status": "in_progress"},
        }
    ]


def test_invalid_request_status(signed_in_client, monkeypatch):
    """Verify that invalid request statuses are rejected."""

    def unexpected_api_call(*args, **kwargs):
        pytest.fail("The API should not be called for an invalid status.")

    monkeypatch.setattr("dashboard.views.get", unexpected_api_call)
    monkeypatch.setattr("dashboard.views.patch", unexpected_api_call)

    response = signed_in_client.post(
        reverse(
            "cooling_centre_update_request_status",
            args=[1, 1],
        ),
        {"status": "invalid_status"},
    )

    assert response.status_code == 302

    assert response.url == reverse(
        "cooling_centre_details",
        args=[1],
    )

    messages = list(response.wsgi_request._messages)

    assert any(
        str(message) == "Please select a valid request status."
        for message in messages
    )


def test_booking_not_linked_to_centre(
    signed_in_client, centre_data, monkeypatch
):
    """Verify that unrelated bookings cannot be used to update requests."""

    def fake_get(path, **kwargs):
        assert path == "/api/centres/1"
        return make_response(centre_data)

    def unexpected_patch(*args, **kwargs):
        pytest.fail("An unrelated booking must not trigger a PATCH request.")

    monkeypatch.setattr("dashboard.views.get", fake_get)
    monkeypatch.setattr("dashboard.views.patch", unexpected_patch)

    response = signed_in_client.post(
        reverse(
            "cooling_centre_update_request_status",
            args=[1, 999],
        ),
        {"status": "in_progress"},
    )

    assert response.status_code == 302

    assert response.url == reverse(
        "cooling_centre_details",
        args=[1],
    )

    messages = list(response.wsgi_request._messages)

    assert any(
        str(message) == "This booking does not belong to the cooling centre."
        for message in messages
    )


def test_request_status_update_api_failure(
    signed_in_client, centre_data, monkeypatch
):
    """Verify that staff are notified when a status update fails."""

    def fake_get(path, **kwargs):
        assert path == "/api/centres/1"
        return make_response(centre_data)

    def fake_patch(path, **kwargs):
        assert path == "/api/requests/id/10"

        return make_response(
            {"message": "Internal server error"},
            status_code=500,
        )

    monkeypatch.setattr("dashboard.views.get", fake_get)
    monkeypatch.setattr("dashboard.views.patch", fake_patch)

    response = signed_in_client.post(
        reverse(
            "cooling_centre_update_request_status",
            args=[1, 1],
        ),
        {"status": "in_progress"},
    )

    assert response.status_code == 302

    assert response.url == reverse(
        "cooling_centre_details",
        args=[1],
    )

    messages = list(response.wsgi_request._messages)

    assert any(
        str(message) == "The support request status could not be updated."
        for message in messages
    )

    assert not any(
        message.level_tag == "success"
        for message in messages
    )


def test_status_update_requires_post(
    signed_in_client, monkeypatch
):
    """Verify that GET requests cannot update request statuses."""

    def unexpected_api_call(*args, **kwargs):
        pytest.fail("GET must not trigger a status update.")

    monkeypatch.setattr("dashboard.views.get", unexpected_api_call)
    monkeypatch.setattr("dashboard.views.patch", unexpected_api_call)

    response = signed_in_client.get(
        reverse(
            "cooling_centre_update_request_status",
            args=[1, 1],
        ),
    )

    assert response.status_code == 405


def test_create_booking_success(signed_in_client, monkeypatch):
    """Staff can create a booking for a support request."""

    post_calls = []

    def fake_post(path, **kwargs):
        post_calls.append({
            "path": path,
            "data": kwargs.get("json"),
        })

        return make_response(
            {
                "id": 2,
                "request_id": 10,
                "centre_id": 1,
                "status": "pending",
            },
            status_code=201,
        )

    monkeypatch.setattr("dashboard.views.post", fake_post)

    response = signed_in_client.post(
        reverse("cooling_centre_create_booking", args=[1]),
        {"request_id": "10"},
    )

    assert response.status_code == 302

    assert post_calls == [
        {
            "path": "/api/bookings/",
            "data": {
                "request_id": 10,
                "centre_id": 1,
            },
        }
    ]

    messages = list(response.wsgi_request._messages)

    assert any(
        str(message) == "Booking created successfully."
        for message in messages
    )


def test_create_booking_invalid_request_id(
    signed_in_client, monkeypatch
):
    """Invalid request IDs are rejected."""

    def unexpected_post(*args, **kwargs):
        pytest.fail("The API must not be called.")

    monkeypatch.setattr("dashboard.views.post", unexpected_post)

    response = signed_in_client.post(
        reverse("cooling_centre_create_booking", args=[1]),
        {"request_id": "invalid"},
    )

    assert response.status_code == 302

    messages = list(response.wsgi_request._messages)

    assert any(
        str(message) == "Please select a valid support request."
        for message in messages
    )


def test_create_booking_centre_unavailable(
    signed_in_client, monkeypatch
):
    """Staff receive an error when the centre is full or closed."""

    def fake_post(path, **kwargs):
        return make_response(
            {"message": "Cooling centre is full"},
            status_code=409,
        )

    monkeypatch.setattr("dashboard.views.post", fake_post)

    response = signed_in_client.post(
        reverse("cooling_centre_create_booking", args=[1]),
        {"request_id": "10"},
    )

    assert response.status_code == 302

    messages = list(response.wsgi_request._messages)

    assert any(
        "closed or has reached full capacity" in str(message)
        for message in messages
    )


def test_booking_creation_requires_post(
    signed_in_client, monkeypatch
):
    """GET requests cannot create bookings."""

    def unexpected_post(*args, **kwargs):
        pytest.fail("GET must not create bookings.")

    monkeypatch.setattr("dashboard.views.post", unexpected_post)

    response = signed_in_client.get(
        reverse("cooling_centre_create_booking", args=[1])
    )

    assert response.status_code == 405
