"""Report routes: read the input, call the service, return JSON. No business rules here."""

from flask.views import MethodView
from flask_smorest import Blueprint

from ..common.auth import authenticate_request
from . import service
from .schemas import ReportSummarySchema, RequestCountsSchema

blp = Blueprint(
    "reports",
    __name__,
    url_prefix="/api/reports",
    description="Dashboard numbers, calculated when they are asked for",
)

@blp.before_request
def protect_blueprint():
    return authenticate_request()

@blp.route("/request-counts")
class RequestCounts(MethodView):
    @blp.doc(
        summary="Get support request counts",
        description=(
            "Returns the number of support requests that are outstanding, "
            "completed, rejected, and the total number of requests."
        ),
    )
    @blp.response(200, RequestCountsSchema)
    def get(self):
        """Count support requests: outstanding, completed, rejected and total."""

        return service.request_counts()

@blp.route("/summary")
class ReportSummary(MethodView):

    @blp.doc(
        summary="Get dashboard summary",
        description=(
            "Returns requests grouped by area and category, cooling centre "
            "capacity and booked places, and average and longest waiting "
            "times for open requests in seconds."
        ),
    )
    @blp.response(200, ReportSummarySchema)
    def get(self):
        """Return dashboard summary statistics."""
        return service.report_summary()
