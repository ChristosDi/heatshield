"""Centre routes: handle HTTP input/output and call the service."""

from flask.views import MethodView
from flask_smorest import Blueprint, abort

from ..common.auth import authenticate_request
from . import service
from .schemas import (
    CoolingCentreCreateSchema,
    CoolingCentreFilterSchema,
    CoolingCentreResponseSchema,
    CoolingCentreUpdateSchema,
)

blp = Blueprint(
    "cooling_centres",
    __name__,
    url_prefix="/api/centres",
    description="Cooling centre operations",
)

@blp.before_request
def protect_blueprint():
    return authenticate_request()

@blp.route("/")
class CoolingCentreList(MethodView):

    @blp.doc(
        summary="List cooling centres",
        description=(
            "Returns cooling centres, optionally filtered by area ID "
            "and centre status."
        ),
    )
    @blp.arguments(CoolingCentreFilterSchema, location="query")
    @blp.response(200, CoolingCentreResponseSchema(many=True))
    @blp.alt_response(400, description="Invalid query parameters")
    def get(self, filters):
        return service.get_cooling_centres(filters)

    @blp.doc(
        summary="Create a cooling centre",
        description="Creates a cooling centre using the supplied details.",
    )
    @blp.arguments(CoolingCentreCreateSchema)
    @blp.response(201, CoolingCentreResponseSchema)
    @blp.alt_response(400, description="Invalid cooling centre data")
    def post(self, data):
        return service.create_cooling_centre(data)


@blp.route("/<int:centre_id>")
class CoolingCentreDetail(MethodView):

    @blp.doc(
        summary="Get a cooling centre",
        description="Returns the cooling centre with the specified ID.",
    )
    @blp.response(200, CoolingCentreResponseSchema)
    @blp.alt_response(404, description="Cooling centre not found")
    def get(self, centre_id):
        centre = service.get_cooling_centre(centre_id)

        if centre is None:
            abort(404, message="Cooling centre not found")

        return centre

    @blp.doc(
        summary="Update a cooling centre",
        description=(
            "Updates the supplied cooling centre fields. Only fields included "
            "in the request are changed. Changes are recorded in the audit log."
        ),
    )
    @blp.arguments(CoolingCentreUpdateSchema)
    @blp.response(200, CoolingCentreResponseSchema)
    @blp.alt_response(400, description="Invalid cooling centre update")
    @blp.alt_response(404, description="Cooling centre not found")
    def patch(self, data, centre_id):
        centre = service.get_cooling_centre(centre_id)

        if centre is None:
            abort(404, message="Cooling centre not found")

        return service.update_cooling_centre(centre, data)