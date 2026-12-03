from flask.views import MethodView
from flask_smorest import Blueprint, abort

from ..common.auth import authenticate_request
from . import service
from .schemas import (
    WelfareVisitCreateSchema,
    WelfareVisitResponseSchema,
    WelfareVisitUpdateSchema,
)

blp = Blueprint(
    "welfare_visits",
    __name__,
    url_prefix="/api/welfare-visits",
    description=(
        "Create, retrieve, update, and delete welfare visits. "
        "A welfare visit links a volunteer to a support request and records "
        "when the visit is scheduled and its current status."
    ),
)


@blp.before_request
def auth():
    """Require a valid staff authentication token for welfare visit endpoints."""
    return authenticate_request()


@blp.route("/")
class WelfareVisitList(MethodView):

    @blp.doc(
        summary="List welfare visits",
        description=(
            "Returns all welfare visits ordered by scheduled date and time, "
            "with the earliest visit first. Each result includes the visit's "
            "ID, scheduled time, volunteer, support request, and status "
            "as defined by the response schema."
        ),
    )
    @blp.response(
        200,
        WelfareVisitResponseSchema(many=True),
        description="The welfare visits were retrieved successfully.",
    )
    @blp.alt_response(
        401,
        description="Authentication is missing, invalid, or expired.",
    )
    def get(self):
        """Retrieve all scheduled welfare visits."""
        return service.get_all_visits()

    @blp.doc(
        summary="Schedule a welfare visit",
        description=(
            "Creates a welfare visit linking an existing volunteer to an "
            "existing support request. The request body must contain the "
            "fields required by WelfareVisitCreateSchema, including the "
            "volunteer ID, support request ID, and scheduled date and time. "
            "The status defaults to 'pending' if it is not supplied."
        ),
    )
    @blp.arguments(WelfareVisitCreateSchema)
    @blp.response(
        201,
        WelfareVisitResponseSchema,
        description="The welfare visit was created successfully.",
    )
    @blp.alt_response(
        400,
        description=(
            "The request body is invalid, or the specified volunteer or "
            "support request does not exist."
        ),
    )
    @blp.alt_response(
        401,
        description="Authentication is missing, invalid, or expired.",
    )
    def post(self, data):
        """Schedule a new welfare visit."""
        return service.create_visit(data)


@blp.route("/<int:visit_id>")
class WelfareVisitDetail(MethodView):

    @blp.doc(
        summary="Get a welfare visit",
        description=(
            "Retrieves the details of one welfare visit using its numeric ID. "
            "The response follows WelfareVisitResponseSchema."
        ),
        parameters=[
            {
                "in": "path",
                "name": "visit_id",
                "required": True,
                "schema": {"type": "integer"},
                "description": "The ID of the welfare visit to retrieve.",
            }
        ],
    )
    @blp.response(
        200,
        WelfareVisitResponseSchema,
        description="The requested welfare visit was found.",
    )
    @blp.alt_response(
        401,
        description="Authentication is missing, invalid, or expired.",
    )
    @blp.alt_response(
        404,
        description="No welfare visit exists with the supplied ID.",
    )
    def get(self, visit_id):
        """Retrieve details of a specific welfare visit."""
        visit = service.get_visit(visit_id)
        if not visit:
            abort(404, description="Welfare visit not found")
        return visit

    @blp.doc(
        summary="Update a welfare visit",
        description=(
            "Updates an existing welfare visit. The request body may include "
            "the fields allowed by WelfareVisitUpdateSchema, such as a new "
            "scheduled time, volunteer, support request, or status. "
            "Only supplied fields are updated. If a volunteer or support "
            "request ID is supplied, that record must exist."
        ),
    )
    @blp.arguments(WelfareVisitUpdateSchema)
    @blp.response(
        200,
        WelfareVisitResponseSchema,
        description="The welfare visit was updated successfully.",
    )
    @blp.alt_response(
        400,
        description=(
            "The update body is invalid, or a supplied volunteer or "
            "support request ID does not exist."
        ),
    )
    @blp.alt_response(
        401,
        description="Authentication is missing, invalid, or expired.",
    )
    @blp.alt_response(
        404,
        description="No welfare visit exists with the supplied ID.",
    )
    def patch(self, data, visit_id):
        """Update an existing welfare visit."""
        visit = service.get_visit(visit_id)
        if not visit:
            abort(404, description="Welfare visit not found")
        return service.update_visit(visit, data)

    @blp.doc(
        summary="Delete a welfare visit",
        description=(
            "Permanently deletes the welfare visit with the supplied ID. "
            "This operation does not return a response body."
        ),
    )
    @blp.response(
        204,
        description="The welfare visit was deleted successfully.",
    )
    @blp.alt_response(
        401,
        description="Authentication is missing, invalid, or expired.",
    )
    @blp.alt_response(
        404,
        description="No welfare visit exists with the supplied ID.",
    )
    def delete(self, visit_id):
        """Delete a welfare visit."""
        visit = service.get_visit(visit_id)
        if not visit:
            abort(404, description="Welfare visit not found")
        service.delete_visit(visit)