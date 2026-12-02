"""Staff authentication and authorisation using Django-issued JWTs."""

from functools import wraps

import jwt
from flask import current_app, g, jsonify, request


def authenticate_request():
    """Verify JWT and extract authenticated staff information."""

    if current_app.config.get("API_TESTING", False):
        g.staff_user_id = 1
        g.staff_username = "test_user"
        g.staff_role = "admin"
        return None

    auth_header = request.headers.get("Authorization")

    if not auth_header or not auth_header.startswith("Bearer "):
        return jsonify({
            "message": "Authentication required"
        }), 401

    token = auth_header.split(" ", 1)[1].strip()

    if not token:
        return jsonify({
            "message": "Authentication token missing"
        }), 401

    try:
        payload = jwt.decode(
            token,
            current_app.config["API_JWT_SECRET"],
            algorithms=["HS256"],
            issuer="heatshield-django",
            options={"require": ["exp", "iss"]}
        )

        user_id = payload.get("user_id")
        username = payload.get("username")
        role = payload.get("role")

        if (
            type(user_id) is not int
            or user_id < 1
            or not isinstance(username, str)
            or not username.strip()
            or not isinstance(role, str)
            or not role.strip()
        ):
            return jsonify({
                "message": "Invalid authentication claims"
            }), 401

        g.staff_user_id = user_id
        g.staff_username = username
        g.staff_role = role

    except jwt.ExpiredSignatureError:
        return jsonify({
            "message": "Authentication token expired"
        }), 401

    except jwt.InvalidTokenError:
        return jsonify({
            "message": "Invalid authentication token"
        }), 401

    return None


def require_authentication(func):
    """Decorator for protecting individual routes."""

    @wraps(func)
    def decorated(*args, **kwargs):

        response = authenticate_request()

        if response is not None:
            return response

        return func(*args, **kwargs)

    return decorated