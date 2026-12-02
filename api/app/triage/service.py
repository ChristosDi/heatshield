"""Triage rules: get a suggestion from the AI adapter and keep it pending until a staff member decides.

Only approve and edit change the support request, and each decision is saved in one commit,
so a request is never changed without its suggestion being marked as decided.
Django calls triage after a request is saved, so an AI failure can never block saving a request.
"""
from datetime import UTC, datetime

from flask import current_app, g
from werkzeug.exceptions import abort

from ai_adapter import AiConfigError, AiUnavailable, get_adapter

from ..extensions import db
from ..requests.constants import CATEGORIES, PRIORITIES
from ..requests.models import SupportRequest
from .models import AiSuggestion

BY_HAND = "The AI suggestion is not available right now. Triage this request by hand."


def find_request(reference):
    support_request = SupportRequest.query.filter_by(reference=reference).first()
    if support_request is None:
        abort(404, description=f"Support request {reference} not found.")
    return support_request


def find_suggestion(suggestion_id):
    suggestion = db.session.get(AiSuggestion, suggestion_id)
    if suggestion is None:
        abort(404, description=f"AI suggestion {suggestion_id} not found.")
    return suggestion


def suggestions_for(reference):
    support_request = find_request(reference)
    return (
        AiSuggestion.query.filter_by(request_id=support_request.id)
        .order_by(AiSuggestion.id.desc())
        .all()
    )


def create_suggestion(reference):
    """Ask the AI for a suggestion and save it as pending. The request itself is not changed."""
    support_request = find_request(reference)

    waiting = AiSuggestion.query.filter_by(request_id=support_request.id, status="pending").first()
    if waiting is not None:
        abort(409, description="This request already has an AI suggestion waiting for a staff decision.")

    try:
        # Only the description is sent, never the resident's details.
        answer = get_adapter().suggest(support_request.description)
    except (AiUnavailable, AiConfigError) as error:
        # The reason goes to the log for the team. It never contains the description (US10f).
        current_app.logger.warning("AI suggestion failed: %s", error)
        abort(503, description=BY_HAND)

    if answer.suggested_category not in CATEGORIES or answer.suggested_priority not in PRIORITIES:
        current_app.logger.warning("AI suggestion refused: category or priority not in the allowed lists")
        abort(503, description=BY_HAND)

    suggestion = AiSuggestion(
        request_id=support_request.id,
        source=answer.source,
        summary=answer.summary,
        missing_info=list(answer.missing_info),
        medical_advice_flag=answer.medical_advice_flag,
        suggested_category=answer.suggested_category,
        suggested_priority=answer.suggested_priority,
        rationale=answer.rationale,
        support_option=answer.support_option,
    )
    db.session.add(suggestion)
    db.session.commit()
    return suggestion


def approve(suggestion):
    """Copy the AI's category and priority into the request."""
    decide(suggestion, "approved", suggestion.suggested_category, suggestion.suggested_priority)
    return suggestion


def edit(suggestion, values):
    """Save the staff member's category and priority into the request, not the AI's."""
    decide(suggestion, "edited", values["category"], values["operational_priority"])
    return suggestion


def reject(suggestion):
    """Mark the suggestion as rejected. The request is not changed."""
    decide(suggestion, "rejected")
    return suggestion


def decide(suggestion, status, category=None, priority=None):
    if suggestion.status != "pending":
        abort(409, description=f"This AI suggestion has already been {suggestion.status}.")

    if category is not None:
        support_request = suggestion.support_request
        support_request.category = category
        support_request.operational_priority = priority

    suggestion.status = status
    suggestion.decided_at = datetime.now(UTC)
    suggestion.decided_by = g.get("staff_username")  # set by the staff sign-in check on the API
    db.session.commit()
