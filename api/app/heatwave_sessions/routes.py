from flask.views import MethodView
from flask_smorest import Blueprint, abort

from ..common.auth import authenticate_request
from . import service
from .schemas import (
    HeatwaveSessionCreateSchema,
    HeatwaveSessionResponseSchema,
    HeatwaveSessionUpdateSchema,
)

blp = Blueprint(
    "heatwave_sessions",
    __name__,
    url_prefix="/api/heatwave-sessions",
    description="Heatwave session operations",
)

@blp.before_request
def protect_blueprint():
    return authenticate_request()

@blp.route("/")
class HeatwaveSessionList(MethodView):

    @blp.doc(
        summary="List heatwave sessions",
        description="Returns heatwave sessions ordered by their start time.",
    )
    @blp.response(200, HeatwaveSessionResponseSchema(many=True))
    def get(self):
        return service.get_heatwave_sessions()

    @blp.doc(
        summary="Create a heatwave session",
        description=(
            "Creates a heatwave session using the supplied details. "
            "The start and end times must form a valid time range."
        ),
    )
    @blp.arguments(HeatwaveSessionCreateSchema)
    @blp.response(201, HeatwaveSessionResponseSchema)
    @blp.alt_response(400, description="Request body failed validation")
    @blp.alt_response(500, description="Could not create heatwave session")
    def post(self, data):
        try:
            return service.create_heatwave_session(data)
        except Exception:
            abort(500, message="Could not create heatwave session.")


@blp.route("/<int:session_id>")
class HeatwaveSessionDetail(MethodView):

    @blp.doc(
        summary="Get a heatwave session",
        description="Returns the heatwave session with the specified ID.",
    )
    @blp.response(200, HeatwaveSessionResponseSchema)
    @blp.alt_response(404, description="Heatwave session not found")
    def get(self, session_id):
        session = service.get_heatwave_session(session_id)

        if session is None:
            abort(404, description="Heatwave session not found.")

        return session

    @blp.doc(
        summary="Update a heatwave session",
        description=(
            "Updates the supplied session fields. The resulting time range "
            "must have ends_at later than starts_at."
        ),
    )
    @blp.arguments(HeatwaveSessionUpdateSchema)
    @blp.response(200, HeatwaveSessionResponseSchema)
    @blp.alt_response(400, description="Invalid update or invalid time range")
    @blp.alt_response(404, description="Heatwave session not found")
    def patch(self, data, session_id):
        session = service.get_heatwave_session(session_id)

        if session is None:
            abort(404, description="Heatwave session not found.")

        try:
            return service.update_heatwave_session(session, data)
        except ValueError as error:
            abort(400, description=str(error))