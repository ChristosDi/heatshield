from flask.views import MethodView
from flask_smorest import Blueprint

blp = Blueprint(
    "health",
    __name__,
    url_prefix="/api/health",
    description="Health check",
)


@blp.route("/")
class HealthCheck(MethodView):

    def get(self):
        return {"status": "ok"}, 200