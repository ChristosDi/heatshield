"""Issue Flask API tokens from the authenticated Django request context."""

from contextvars import ContextVar
from datetime import datetime, timedelta, timezone

import jwt
from django.conf import settings

from staff.roles import role_of

TOKEN_LIFETIME = timedelta(minutes=5)
ISSUER = "heatshield-django"
_current_user = ContextVar("flask_api_user", default=None)


class ApiIdentityMiddleware:
    """Keep the current user isolated to this request, even on failure."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = request.user
        identity = _current_user.set(user if user.is_authenticated else None)
        try:
            return self.get_response(request)
        finally:
            _current_user.reset(identity)


def bearer_token():
    """Sign a fresh token for a real, active staff member with an assigned role."""
    secret = settings.API_JWT_SECRET
    user = _current_user.get()
    if not secret or user is None or not user.is_active:
        return None

    role = role_of(user)
    if role is None:
        return None

    now = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "user_id": user.pk,
            "username": user.get_username(),
            "role": role,
            "iss": ISSUER,
            "iat": now,
            "exp": now + TOKEN_LIFETIME,
        },
        secret,
        algorithm="HS256",
    )
