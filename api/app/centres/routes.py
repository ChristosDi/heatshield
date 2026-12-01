"""Centre routes: handle HTTP input/output and call the service."""

from flask.views import MethodView
from flask_smorest import Blueprint, abort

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


@blp.route("/")
class CoolingCentreList(MethodView):

    @blp.arguments(CoolingCentreFilterSchema, location="query")
    @blp.response(200, CoolingCentreResponseSchema(many=True))
    def get(self, filters):
        return service.get_cooling_centres(filters)

    @blp.arguments(CoolingCentreCreateSchema)
    @blp.response(201, CoolingCentreResponseSchema)
    def post(self, data):
        return service.create_cooling_centre(data)


@blp.route("/<int:centre_id>")
class CoolingCentreDetail(MethodView):

    @blp.response(200, CoolingCentreResponseSchema)
    def get(self, centre_id):
        centre = service.get_cooling_centre(centre_id)

        if centre is None:
            abort(404, message="Cooling centre not found")

        return centre

    @blp.arguments(CoolingCentreUpdateSchema)
    @blp.response(200, CoolingCentreResponseSchema)
    def patch(self, data, centre_id):
        centre = service.get_cooling_centre(centre_id)

        if centre is None:
            abort(404, message="Cooling centre not found")

        return service.update_cooling_centre(centre, data)