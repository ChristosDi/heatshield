from django.urls import path

from . import geography, reporting, views

urlpatterns = [
    path("", views.home, name="home"),
    path("reports/", reporting.reports, name="reports"),
    path("geography/", geography.overview, name="geography"),

    path(
    "bookings/create/",
    views.booking_create,
    name="booking_create",
),

    path("requests/", views.request_dashboard, name="request_dashboard"),
    path("requests/create/", views.request_create, name="request_create"),
    path(
        "requests/<str:reference>/",
        views.request_detail,
        name="request_detail",
    ),
    path(
        "requests/<str:reference>/edit/",
        views.request_edit,
        name="request_edit",
    ),
    path(
        "requests/<str:reference>/delete/",
        views.request_delete,
        name="request_delete",
    ),
    path(
        "requests/<str:reference>/ai/generate/",
        views.ai_generate,
        name="ai_generate",
    ),
    path(
        "requests/<str:reference>/ai/<int:suggestion_id>/<str:action>/",
        views.ai_decide,
        name="ai_decide",
    ),

    path(
        "cooling-centres/",
        views.cooling_centre_dashboard,
        name="cooling_centre_dashboard",
    ),
    path(
        "cooling-centres/create/",
        views.cooling_centre_create,
        name="cooling_centre_create",
    ),
    path(
        "cooling-centres/<int:centre_id>/bookings/create/",
        views.cooling_centre_create_booking,
        name="cooling_centre_create_booking",
    ),
    path(
        "cooling-centres/<int:centre_id>/bookings/<int:booking_id>/update-request-status/",
        views.cooling_centre_update_request_status,
        name="cooling_centre_update_request_status",
    ),
    path(
        "cooling-centres/<int:centre_id>/",
        views.cooling_centre_details,
        name="cooling_centre_details",
    ),
    path(
        "cooling-centres/<int:centre_id>/edit",
        views.cooling_centre_edit,
        name="cooling_centre_edit",
    ),
]
