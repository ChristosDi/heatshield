from unittest.mock import Mock, patch

import pytest
from django.contrib.auth.models import User
from django.urls import reverse


PRIVACY_GUIDANCE = (
    "Please do not include names or contact details in the description."
)


@pytest.fixture
def signed_in_client(client, db):
    user = User.objects.create_user(
        username="test_worker",
        password="fictional-pass-123",
    )
    client.force_login(user)
    return client


def make_response(data):
    """Create a mocked Flask API response."""
    response = Mock()
    response.status_code = 200
    response.json.return_value = data
    return response


def test_create_request_displays_privacy_guidance(signed_in_client):
    """The creation form displays accessible privacy guidance."""
    with patch("dashboard.views.get") as mock_get:
        mock_get.side_effect = [
            make_response([]),
            make_response([]),
        ]

        response = signed_in_client.get(reverse("request_create"))

    assert response.status_code == 200

    page = response.content.decode()
    assert PRIVACY_GUIDANCE in page
    assert 'id="description-help"' in page
    assert 'aria-describedby="description-help"' in page


def test_edit_request_displays_privacy_guidance(signed_in_client):
    """The editing form displays accessible privacy guidance."""
    support_request = {
        "id": 1,
        "reference": "HS-TEST001",
        "resident_name": "Test Resident",
        "description": "Requires access to a cooling centre.",
        "category": "cooling_space",
        "area_id": 1,
        "operational_priority": "normal",
        "status": "pending",
    }

    with patch("dashboard.views.get") as mock_get:
        mock_get.side_effect = [
            make_response(support_request),
            make_response([{"id": 1, "name": "Bolton"}]),
        ]

        response = signed_in_client.get(
            reverse(
                "request_edit",
                kwargs={"reference": "HS-TEST001"},
            )
        )

    assert response.status_code == 200

    page = response.content.decode()
    assert PRIVACY_GUIDANCE in page
    assert 'id="description-help"' in page
    assert 'aria-describedby="description-help"' in page