"""Audit routes: read the input, call the service, return JSON. No business rules here."""

# from flask.views import MethodView
# from flask_smorest import Blueprint
# from marshmallow import ValidationError

# from .models import AuditEntry
# from .schemas import AuditEntryCreateSchema, AuditEntryResponseSchema
# from .service import (
#     create_audit_entry,
#     get_audit_entries,
#     get_audit_entries_by_entity,
#     get_audit_entries_by_staff,
#     get_audit_entry_by_id,
# )

# blp = Blueprint(
#     "Audit Entries",
#     __name__,
#     url_prefix="/api/audit",
#     description="Operations for audit entries"
# )


# @blp.route("/")
# class AuditEntryList(MethodView):

#     # GET all audit entries
#     @blp.response(200, AuditEntryResponseSchema(many=True))
#     def get(self):
#         return get_audit_entries()

#     # POST create an audit entry
#     @blp.arguments(AuditEntryCreateSchema)
#     @blp.response(201, AuditEntryResponseSchema)
#     def post(self, data):
#         return create_audit_entry(
#             action=data["action"],
#             details=data["details"],
#             entity_type=data["entity_type"],
#             entity_id=data["entity_id"],
#             staff_username=data.get("staff_username"),
#             ai_gen=data.get("ai_gen", False)
#         )


# @blp.route("/<int:audit_id>")
# class AuditEntryDetail(MethodView):

#     # GET audit entry by ID
#     @blp.response(200, AuditEntryResponseSchema)
#     def get(self, audit_id):
#         entry = get_audit_entry_by_id(audit_id)

#         if not entry:
#             blp.abort(404, message="Audit entry not found")

#         return entry


# @blp.route("/staff/<string:username>")
# class AuditEntryByStaff(MethodView):

#     # GET audit entries by staff username
#     @blp.response(200, AuditEntryResponseSchema(many=True))
#     def get(self, username):
#         return get_audit_entries_by_staff(username)


# @blp.route("/entity/<string:entity_type>/<int:entity_id>")
# class AuditEntryByEntity(MethodView):

#     # GET audit entries by entity
#     @blp.response(200, AuditEntryResponseSchema(many=True))
#     def get(self, entity_type, entity_id):
#         return get_audit_entries_by_entity(
#             entity_type,
#             entity_id
#         )
