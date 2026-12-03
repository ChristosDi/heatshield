"""App settings, read from environment variables."""

import os
from pathlib import Path
from typing import ClassVar

from dotenv import load_dotenv

env_path = Path(__file__).resolve().parents[2] / ".env"
load_dotenv(env_path)


class Config:
    # Each developer has a local SQLite file built from the migrations.
    # A relative SQLite path is created inside the instance/ folder, which Git ignores.
    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL", "sqlite:///heatshield.db")
    API_JWT_SECRET = os.environ.get("API_JWT_SECRET")
    API_TESTING=os.environ.get("API_TESTING", "").lower() == "true"

    # flask-smorest needs these three to start. The API docs page is added later.
    API_TITLE = "HeatShield API"
    API_VERSION = "v1"
    OPENAPI_VERSION = "3.0.3"

    PROPAGATE_VALIDATION_ERROR = False

    OPENAPI_URL_PREFIX = "/"
    OPENAPI_SWAGGER_UI_PATH = "/swagger-ui"
    OPENAPI_SWAGGER_UI_URL = "https://cdn.jsdelivr.net/npm/swagger-ui-dist/"
    API_SPEC_OPTIONS: ClassVar[dict] = {
        "components": {
            "securitySchemes": {
                "BearerAuth": {
                    "type": "http",
                    "scheme": "bearer",
                    "bearerFormat": "JWT",
                    "description": (
                        "Provide a valid JWT issued by HeatShield Django. "
                        "The token must include user_id, username, role, exp, and iss."
                    ),
                }
            }
        },
        "security": [{"BearerAuth": []}],
    }
