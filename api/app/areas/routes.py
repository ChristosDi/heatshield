from flask.views import MethodView
from flask_smorest import Blueprint, abort

from ..common.auth import authenticate_request
from . import service
from .schemas import AreaCreateSchema, AreaOptionSchema, AreaResponseSchema

blp = Blueprint(
    "areas",
    __name__,
    url_prefix="/api/areas",
    description="Operations for managing areas",
)


@blp.before_request
def protect_blueprint():
    return authenticate_request()


@blp.route("/")
class AreaList(MethodView):
    @blp.doc(
        summary="List areas",
        description=(
            "Returns areas ordered by name. Intended for staff dropdowns "
            "and other area-selection controls."
        ),
    )
    @blp.response(200, AreaOptionSchema(many=True))
    def get(self):
        """Return areas for dropdowns."""
        return service.get_all_areas()

    @blp.doc(
        summary="Create an area",
        description=(
            "Creates an area using the supplied name. Names are trimmed, "
            "must not be blank, and must be unique regardless of capitalization."
        ),
    )
    @blp.arguments(AreaCreateSchema)
    @blp.response(201, AreaResponseSchema)
    def post(self, data):
        """Create an area."""
        try:
            return service.create_area(data)
        except ValueError as error:
            abort(400, message=str(error))
