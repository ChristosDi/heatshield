from enum import StrEnum

ENTITY_TYPES = {
    "COOLING_CENTRE": "cooling_centre",
    "SUPPORT_REQUEST": "support_request",
    "AI_SUGGESTION": "ai_suggestion",
    "SUGGESTION_RULE": "suggestion_rule",
    "ESCALATION": "escalation",
    "STAFF_USER": "staff_user",
    "AUDIT_ENTRY": "audit_entry",
    "AREA": "area",
}

AUDIT_ACTIONS = {
    # Support requests
    "REQUEST_CREATE": "request.create",
    "REQUEST_UPDATE": "request.update",
    "REQUEST_STATUS": "request.status",
    "REQUEST_PRIORITY": "request.priority",
    "REQUEST_CATEGORY": "request.category",
    "REQUEST_AREA": "request.area",
    "REQUEST_RESOLVE": "request.resolve",
    "REQUEST_REOPEN": "request.reopen",
    # Cooling centres
    "CENTRE_CAPACITY": "centre.capacity",
    "CENTRE_CLOSE": "centre.close",
    "CENTRE_REOPEN": "centre.reopen",
    # Bookings
    "BOOKING_CREATE": "booking.create",
    "BOOKING_CANCEL": "booking.cancel",
    "BOOKING_APPROVE": "booking.approve",
    "BOOKING_REJECT": "booking.reject",
    "BOOKING_REASSIGN": "booking.reassign",
    "BOOKING_FLAG_AFFECTED": "booking.flag_affected",
    # Area
    "AREA_CREATE": "area.create",
    "AREA_UPDATE": "area.update",
    "AREA_DELETE": "area.delete",
    # AI suggestions
    "AI_GENERATE": "ai.generate",
    "AI_APPROVE": "ai.approve",
    "AI_REJECT": "ai.reject",
    "AI_EDIT": "ai.edit",
    "AI_OVERRIDE": "ai.override",
    # Security
    "AUTH_LOGIN": "auth.login",
    "AUTH_LOGOUT": "auth.logout",
    "AUTH_DENIED": "auth.denied",
}


class EntityType(StrEnum):
    AREA = "area"
    BOOKING = "booking"
    COOLING_CENTRE = "cooling_centre"
    SUPPORT_REQUEST = "support_request"
    AI_SUGGESTION = "ai_suggestion"
    SUGGESTION_RULE = "suggestion_rule"
    ESCALATION = "escalation"
    STAFF_USER = "staff_user"
    AUDIT_ENTRY = "audit_entry"


class AuditAction(StrEnum):
    AREA_CREATE = "area.create"
    AREA_UPDATE = "area.update"
    AREA_DELETE = "area.delete"
    # Support requests
    REQUEST_CREATE = "request.create"
    REQUEST_UPDATE = "request.update"
    REQUEST_STATUS = "request.status"
    REQUEST_PRIORITY = "request.priority"
    REQUEST_CATEGORY = "request.category"
    REQUEST_AREA = "request.area"
    REQUEST_RESOLVE = "request.resolve"
    REQUEST_REOPEN = "request.reopen"
    REQUEST_DELETE = "request.delete"

    # Cooling centres
    CENTRE_CAPACITY = "centre.capacity"
    CENTRE_CLOSE = "centre.close"
    CENTRE_REOPEN = "centre.reopen"
    CENTRE_CREATE = "centre.create"
    CENTRE_UPDATE = "centre.update"

    # Bookings
    BOOKING_CREATE = "booking.create"
    BOOKING_CANCEL = "booking.cancel"
    BOOKING_APPROVE = "booking.approve"
    BOOKING_REJECT = "booking.reject"
    BOOKING_REASSIGN = "booking.reassign"
    BOOKING_FLAG_AFFECTED = "booking.flag_affected"
    BOOKING_STATUS = "booking.status"
    BOOKING_DELETE = "booking.delete"

    # AI suggestions
    AI_GENERATE = "ai.generate"
    AI_APPROVE = "ai.approve"
    AI_REJECT = "ai.reject"
    AI_EDIT = "ai.edit"
    AI_OVERRIDE = "ai.override"

    # Security
    AUTH_LOGIN = "auth.login"
    AUTH_LOGOUT = "auth.logout"
    AUTH_DENIED = "auth.denied"
