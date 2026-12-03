"""Verify the Django-to-Flask JWT contract without a live Flask server."""

from unittest.mock import Mock

import jwt
import pytest
import requests
from django.contrib.auth.models import AnonymousUser, Group
from django.urls import reverse

from dashboard import api_client
from dashboard.api_auth import ApiIdentityMiddleware, bearer_token

pytestmark = pytest.mark.django_db


@pytest.fixture
def staff_user(django_user_model):
    user = django_user_model.objects.create_user(username="jwt_staff", password="test-password")
    group, _ = Group.objects.get_or_create(name="coordinator")
    user.groups.add(group)
    return user


@pytest.fixture
def transport(monkeypatch):
    response = requests.Response()
    response.status_code = 200
    response._content = b'{"outstanding": 0, "completed": 0, "rejected": 0, "total": 0}'
    mock = Mock(return_value=response)
    monkeypatch.setattr(requests.Session, "request", mock)
    return mock


def within_request(rf, user, callback):
    request = rf.get("/")
    request.user = user
    return ApiIdentityMiddleware(lambda request: callback())(request)


def claims(transport, settings):
    header = transport.call_args.kwargs["headers"]["Authorization"]
    assert header.startswith("Bearer ")
    return jwt.decode(
        header.split(" ", 1)[1],
        settings.API_JWT_SECRET,
        algorithms=["HS256"],
        issuer="heatshield-django",
        options={"require": ["exp", "iss"]},
    )


@pytest.mark.parametrize("method", ["get", "post", "patch", "delete"])
def test_each_http_method_signs_staff_identity(method, rf, staff_user, transport, settings):
    original_headers = {"X-Test": "preserved"}
    within_request(
        rf, staff_user,
        lambda: getattr(api_client, method)("/api/example", timeout=15, headers=original_headers),
    )
    payload = claims(transport, settings)
    assert payload["user_id"] == staff_user.pk
    assert payload["username"] == staff_user.username
    assert payload["role"] == "coordinator"
    assert payload["exp"] - payload["iat"] == 300
    assert transport.call_args.kwargs["timeout"] == 15
    assert transport.call_args.kwargs["headers"]["X-Test"] == "preserved"
    assert original_headers == {"X-Test": "preserved"}
    assert bearer_token() is None


@pytest.mark.parametrize("role", ["support_worker", "admin"])
def test_token_uses_assigned_role(role, rf, staff_user, transport, settings):
    group, _ = Group.objects.get_or_create(name=role)
    staff_user.groups.set([group])
    within_request(rf, staff_user, lambda: api_client.get("/api/example"))
    assert claims(transport, settings)["role"] == role


def test_anonymous_request_has_no_token(rf, transport):
    within_request(rf, AnonymousUser(), lambda: api_client.get("/api/example"))
    assert "Authorization" not in (transport.call_args.kwargs.get("headers") or {})


def test_staff_without_role_has_no_token(rf, staff_user, transport):
    staff_user.groups.clear()
    within_request(rf, staff_user, lambda: api_client.get("/api/example"))
    assert "Authorization" not in (transport.call_args.kwargs.get("headers") or {})


def test_inactive_staff_has_no_token(rf, staff_user, transport):
    staff_user.is_active = False
    within_request(rf, staff_user, lambda: api_client.get("/api/example"))
    assert "Authorization" not in (transport.call_args.kwargs.get("headers") or {})


def test_missing_key_supports_pre_jwt_api(rf, staff_user, transport, settings):
    settings.API_JWT_SECRET = None
    within_request(rf, staff_user, lambda: api_client.get("/api/example"))
    assert "Authorization" not in (transport.call_args.kwargs.get("headers") or {})


def test_identity_cleared_on_exception(rf, staff_user):
    def fail():
        assert bearer_token() is not None
        raise RuntimeError("simulated view failure")

    with pytest.raises(RuntimeError, match="simulated view failure"):
        within_request(rf, staff_user, fail)
    assert bearer_token() is None


def test_real_dashboard_request_uses_signed_token(client, staff_user, transport, settings):
    client.force_login(staff_user)
    response = client.get(reverse("home"))
    assert response.status_code == 200
    assert claims(transport, settings)["user_id"] == staff_user.pk
    assert bearer_token() is None


def test_second_staff_request_does_not_reuse_first_identity(rf, staff_user, django_user_model, transport, settings):
    second = django_user_model.objects.create_user(username="second_staff")
    group, _ = Group.objects.get_or_create(name="support_worker")
    second.groups.add(group)
    within_request(rf, staff_user, lambda: api_client.get("/api/example"))
    assert claims(transport, settings)["user_id"] == staff_user.pk
    within_request(rf, second, lambda: api_client.get("/api/example"))
    payload = claims(transport, settings)
    assert payload["user_id"] == second.pk
    assert payload["role"] == "support_worker"
    assert bearer_token() is None
