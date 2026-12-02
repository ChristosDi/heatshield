"""AI triage routes: read the input, call the service, return JSON. No business rules here."""
from flask.views import MethodView
from flask_smorest import Blueprint

from . import service
from .schemas import SuggestionEditSchema, SuggestionResponseSchema

blp = Blueprint(
    "triage",
    __name__,
    url_prefix="/api/triage",
    description="AI triage suggestions that staff approve, edit or reject",
)


@blp.route("/requests/<string:reference>/suggestions")
class RequestSuggestions(MethodView):
    @blp.doc(
        summary="List a request's AI suggestions",
        description="Every suggestion made for this request, newest first.",
    )
    @blp.response(200, SuggestionResponseSchema(many=True))
    @blp.alt_response(404, description="Request not found")
    def get(self, reference):
        return service.suggestions_for(reference)

    @blp.doc(
        summary="Ask the AI for a triage suggestion",
        description=(
            "Sends the request's description (never the resident's details) to the AI and saves the answer "
            "as a pending suggestion. The request itself is not changed until a staff member decides."
        ),
    )
    @blp.response(201, SuggestionResponseSchema)
    @blp.alt_response(404, description="Request not found")
    @blp.alt_response(409, description="A suggestion for this request is still waiting for a decision")
    @blp.alt_response(503, description="The AI is unavailable or gave an answer that is not allowed: triage by hand")
    def post(self, reference):
        return service.create_suggestion(reference)


@blp.route("/suggestions/<int:suggestion_id>")
class SuggestionDetail(MethodView):
    @blp.doc(summary="Get one AI suggestion")
    @blp.response(200, SuggestionResponseSchema)
    @blp.alt_response(404, description="Suggestion not found")
    def get(self, suggestion_id):
        return service.find_suggestion(suggestion_id)


@blp.route("/suggestions/<int:suggestion_id>/approve")
class ApproveSuggestion(MethodView):
    @blp.doc(
        summary="Approve an AI suggestion",
        description="Copies the suggested category and priority into the request.",
    )
    @blp.response(200, SuggestionResponseSchema)
    @blp.alt_response(404, description="Suggestion not found")
    @blp.alt_response(409, description="Suggestion already decided")
    def post(self, suggestion_id):
        return service.approve(service.find_suggestion(suggestion_id))


@blp.route("/suggestions/<int:suggestion_id>/edit")
class EditSuggestion(MethodView):
    @blp.doc(
        summary="Edit an AI suggestion",
        description="Saves the staff member's category and priority into the request instead of the AI's.",
    )
    @blp.arguments(SuggestionEditSchema)
    @blp.response(200, SuggestionResponseSchema)
    @blp.alt_response(400, description="Category or priority missing or not allowed")
    @blp.alt_response(404, description="Suggestion not found")
    @blp.alt_response(409, description="Suggestion already decided")
    def post(self, values, suggestion_id):
        return service.edit(service.find_suggestion(suggestion_id), values)


@blp.route("/suggestions/<int:suggestion_id>/reject")
class RejectSuggestion(MethodView):
    @blp.doc(
        summary="Reject an AI suggestion",
        description="Marks the suggestion as rejected. The request is not changed.",
    )
    @blp.response(200, SuggestionResponseSchema)
    @blp.alt_response(404, description="Suggestion not found")
    @blp.alt_response(409, description="Suggestion already decided")
    def post(self, suggestion_id):
        return service.reject(service.find_suggestion(suggestion_id))
