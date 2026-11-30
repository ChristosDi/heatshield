ENTITY_TYPES = {
    "COOLING_CENTRE": "cooling_centre",
    "SUPPORT_REQUEST": "support_request",
    "AI_SUGGESTION": "ai_suggestion",
    "SUGGESTION_RULE": "suggestion_rule",
    "ESCALATION": "escalation",
    "STAFF_USER": "staff_user",
    "AUDIT_ENTRY": "audit_entry"
}

AUDIT_ACTIONS = {
    # Support requests
    "CREATE": "create",
    "UPDATE": "update",
    "STATUS_CHANGE": "status_change",
    "PRIORITY_CHANGE": "priority_change",
    "CATEGORY_CHANGE": "category_change",
    "ASSIGN_AREA": "assign_area",
    "RESOLVE": "resolve",
    "REOPEN": "reopen",

    # Cooling centres
    "CAPACITY_CHANGE": "capacity_change",
    "CLOSE": "close",
    "REOPEN_CENTRE": "reopen",

    # Bookings
    "CREATE": "create",
    "CANCEL": "cancel",
    "APPROVE": "approve",
    "REJECT": "reject",
    "REASSIGN": "reassign",
    "FLAG_AFFECTED": "flag_affected",

    # AI
    "AI_SUGGESTION_GENERATED": "ai_suggestion_generated",
    "AI_SUGGESTION_APPROVED": "ai_suggestion_approved",
    "AI_SUGGESTION_REJECTED": "ai_suggestion_rejected",
    "AI_SUGGESTION_EDITED": "ai_suggestion_edited",
    "AI_SUGGESTION_OVERRIDDEN": "ai_suggestion_overridden",

    # Security
    "LOGIN": "login",
    "LOGOUT": "logout",
    "ACCESS_DENIED": "access_denied"
}