"""Tests for the support request counts on the dashboard home page.

The Flask API is replaced by the fake in web/conftest.py. All data is fictional.
"""
import re
import pytest
from django.contrib.auth.models import User
from django.urls import reverse

COUNTS = {"outstanding": 3, "completed": 3, "rejected": 1, "total": 7}


@pytest.fixture
def signed_in_client(client, db):
    """A test browser signed in as a fictional staff member."""
    client.force_login(User.objects.create_user("test_worker", password="fictional-pass-123"))
    return client



def test_home_page_shows_the_counts(signed_in_client, fake_flask):
    """The home page shows each count from the API next to its name."""

    fake_flask.answer(COUNTS)

    response = signed_in_client.get(reverse("home"))

    assert response.status_code == 200
    assert response.context["counts"] == COUNTS

    for label, number in [
        ("OUTSTANDING", 3),
        ("COMPLETED", 3),
        ("REJECTED", 1),
        ("TOTAL REQUESTS", 7),
    ]:
        assert_displayed_count(response, label, number)




def test_counts_change_when_a_request_status_changes(
    signed_in_client, fake_flask
):
    """When a request is completed in Flask, the next page load shows the new numbers."""

    fake_flask.answer(COUNTS)
    response = signed_in_client.get(reverse("home"))

    assert_displayed_count(response, "OUTSTANDING", 3)
    assert_displayed_count(response, "COMPLETED", 3)

    fake_flask.answer({
        "outstanding": 2,
        "completed": 4,
        "rejected": 1,
        "total": 7,
    })

    response = signed_in_client.get(reverse("home"))

    assert response.status_code == 200
    assert_displayed_count(response, "OUTSTANDING", 2)
    assert_displayed_count(response, "COMPLETED", 4)
    assert_displayed_count(response, "REJECTED", 1)
    assert_displayed_count(response, "TOTAL REQUESTS", 7)




def test_zero_counts_are_shown_not_hidden(
    signed_in_client, fake_flask
):
    """With no requests, the page shows zero rather than an error message."""

    fake_flask.answer({
        "outstanding": 0,
        "completed": 0,
        "rejected": 0,
        "total": 0,
    })

    response = signed_in_client.get(reverse("home"))

    assert response.status_code == 200

    for label in [
        "OUTSTANDING",
        "COMPLETED",
        "REJECTED",
        "TOTAL REQUESTS",
    ]:
        assert_displayed_count(response, label, 0)

    assert b"can't be loaded" not in response.content



def test_home_page_still_loads_when_the_api_is_down(signed_in_client):
    """If Flask is down, staff still get the page, with a message instead of an error page."""
    response = signed_in_client.get(reverse("home"))

    assert response.status_code == 200
    assert response.context["counts"] is None
    assert b"The request counts can't be loaded right now" in response.content



def test_home_page_uses_responsive_bootstrap_layout(
    signed_in_client, fake_flask
):
    """Verify that the dashboard loads Bootstrap and uses responsive columns."""

    fake_flask.answer(COUNTS)

    response = signed_in_client.get(reverse("home"))

    assert response.status_code == 200

    assert b"bootstrap.min.css" in response.content
    assert b'class="col-12 col-sm-6 col-xl-3"' in response.content




def assert_displayed_count(response, label, number):
    """Verify that a dashboard label is immediately followed by its expected count."""

    page = response.content.decode()

    pattern = (
        rf"<p\b[^>]*>\s*{re.escape(label)}\s*</p>"
        rf"\s*<h2\b[^>]*>\s*{number}\s*</h2>"
    )

    assert re.search(pattern, page), (
        f"Expected {label} to display {number}"
    )
