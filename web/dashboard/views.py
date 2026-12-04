import logging
from datetime import datetime

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden
from django.views.decorators.http import require_POST
import requests
from django.shortcuts import redirect, render
from staff.roles import ADMIN, COORDINATOR, role_of

from . import api_client
from .api_client import delete, get, patch, post
from .constants import CATEGORIES, PRIORITIES, STATUSES
from .home_analytics import load_summary, status_distribution
from .home_attention import load_request_attention, load_capacity_alerts

logger = logging.getLogger(__name__)


def home(request):
    """Show the staff role, request counts and operational analytics."""
    try:
        counts = api_client.request_counts()
    except api_client.ApiUnavailable:
        logger.warning("Dashboard counts unavailable", exc_info=True)
        counts = None
    return render(
        request,
        "dashboard/home.html",
        {
            "role": role_of(request.user),
            "counts": counts,
            "status_distribution": status_distribution(counts),
            "operational_summary": load_summary(),
            "request_attention": load_request_attention(),
            "capacity_alerts": load_capacity_alerts(),
        },
    )

def request_dashboard(request):
    """Display and filter support requests."""

    filters = {
        "category": request.GET.get("category", "").strip(),
        "status": request.GET.get("status", "").strip(),
        "operational_priority": request.GET.get("priority", "").strip(),
        "area_id": request.GET.get("area_id", "").strip(),
        "search": request.GET.get("search", "").strip(),
    }

    # Only send filters that have values.
    params = {key: value for key, value in filters.items() if value}

    support_requests = []
    areas = []
    error = None

    # Retrieve filtered support requests.
    try:
        response = get("/api/requests/", params=params)
        response.raise_for_status()
        support_requests = response.json()

        for item in support_requests:
            if item.get("created_at"):
                item["created_at"] = datetime.fromisoformat(item["created_at"])

    except requests.RequestException:
        logger.warning(
            "Could not retrieve support requests",
            exc_info=True,
        )
        error = "Support requests are currently unavailable."

    # Retrieve areas for the area dropdown.
    try:
        areas_response = get("/api/areas/")
        areas_response.raise_for_status()
        areas = areas_response.json()

    except requests.RequestException:
        logger.warning("Could not retrieve areas", exc_info=True)
        error = error or "Area information is currently unavailable."

    return render(
        request,
        "dashboard/requests/dashboard.html",
        {
            "support_requests": support_requests,
            "areas": areas,
            "category_choices": CATEGORIES,
            "status_choices": STATUSES,
            "priority_choices": PRIORITIES,
            "error": error,
        },
    )


def request_detail(request, reference):
    """Display details of an individual support request."""
    ai_suggestion = None
    ai_error = None

    try:
        response = get(f"/api/requests/{reference}")
        response.raise_for_status()

        support_request = response.json()
        error = None

        if support_request.get("created_at"):
            support_request["created_at"] = datetime.fromisoformat(
                support_request["created_at"]
            )

    except requests.HTTPError as exc:
        logger.warning(
            "Could not retrieve support request %s: %s",
            reference,
            exc,
        )

        support_request = None

        if exc.response is not None and exc.response.status_code == 404:
            error = "Support request not found."
        else:
            error = "Could not retrieve this support request."

    except requests.RequestException:
        logger.warning(
            "Flask API unavailable for support request %s",
            reference,
            exc_info=True,
        )
        support_request = None
        error = "The support request service is currently unavailable."

    # Retrieve AI suggestions separately from the confirmed request.
    if support_request is not None:
        try:
            suggestions = api_client.get_json(
                f"/api/triage/requests/{reference}/suggestions"
            )

            if not isinstance(suggestions, list):
                raise api_client.ApiUnavailable(
                    "Unexpected AI suggestions response"
                )

            if not all(isinstance(item, dict) for item in suggestions):
                raise api_client.ApiUnavailable(
                    "Unexpected AI suggestion format"
                )

            # Prefer a pending suggestion; otherwise show the latest decision.
            ai_suggestion = next(
                (
                    item for item in suggestions
                    if item.get("status") == "pending"
                ),
                suggestions[0] if suggestions else None,
            )

        except api_client.ApiUnavailable:
            logger.warning(
                "Could not retrieve AI suggestions for request %s",
                reference,
                exc_info=True,
            )
            ai_error = (
                "AI suggestions are currently unavailable. "
                "Triage this request by hand."
            )

    return render(
        request,
        "dashboard/requests/detail.html",
        {
            "request_id": reference,
            "support_request": support_request,
            "error": error,
            "ai_suggestion": ai_suggestion,
            "ai_error": ai_error,
            "can_review_ai": _can_review_ai(request.user),
            "category_choices": CATEGORIES,
            "priority_choices": PRIORITIES,
        },
    )


def _can_review_ai(user):
    """Only coordinators and administrators can decide AI suggestions."""
    return user.is_authenticated and role_of(user) in (COORDINATOR, ADMIN)


def _ai_http_error(request, exc, *, generating=False):
    """Translate API failures into staff-facing messages without exposing AI text."""
    status = exc.response.status_code if exc.response is not None else None
    if status == 409:
        message = (
            "A pending suggestion already exists. Review it below."
            if generating else
            "The decision conflicts with the current request or suggestion state. "
            "Review the latest details before trying again."
        )
    elif status == 400:
        message = "The AI action was rejected. Check the selected values."
    elif status in (401, 403):
        message = "You are not authorised to perform this AI action."
    elif status == 404:
        message = "The support request or AI suggestion was not found."
    else:
        message = (
            "The AI suggestion is not available right now. Triage this request by hand."
            if generating else
            "The AI decision could not be confirmed. Review the latest details before retrying."
        )
    messages.error(request, message)


@require_POST
@login_required
def ai_generate(request, reference):
    """Ask Flask to generate and store an unconfirmed suggestion."""
    try:
        response = post(
            f"/api/triage/requests/{reference}/suggestions", timeout=15
        )
        response.raise_for_status()
        if response.status_code != 201:
            raise requests.RequestException("Unexpected AI generation response")
        messages.success(request, "AI suggestion generated. Review it before taking action.")
    except requests.HTTPError as exc:
        _ai_http_error(request, exc, generating=True)
    except requests.RequestException:
        logger.warning("AI generation unavailable for request %s", reference, exc_info=True)
        messages.error(
            request,
            "The AI suggestion is not available right now. Triage this request by hand.",
        )
    return redirect("request_detail", reference=reference)


@require_POST
@login_required
def ai_decide(request, reference, suggestion_id, action):
    """Validate a staff decision and let Flask apply it to the confirmed request."""
    if not _can_review_ai(request.user):
        return HttpResponseForbidden("You are not authorised to review AI suggestions.")

    if action not in ("approve", "edit", "reject"):
        messages.error(request, "Invalid AI review action.")
        return redirect("request_detail", reference=reference)

    payload = {}
    if action == "edit":
        category = request.POST.get("category", "")
        priority = request.POST.get("operational_priority", "")
        if (
            category not in [value for value, label in CATEGORIES]
            or priority not in [value for value, label in PRIORITIES]
        ):
            messages.error(request, "Please select a valid category and priority.")
            return redirect("request_detail", reference=reference)
        payload = {"category": category, "operational_priority": priority}

    path = f"/api/triage/suggestions/{suggestion_id}"
    try:
        # Verify ownership and current state; never trust a submitted suggestion ID.
        response = get(path)
        response.raise_for_status()
        suggestion = response.json()
        if (
            not isinstance(suggestion, dict)
            or suggestion.get("id") != suggestion_id
            or suggestion.get("request_reference") != reference
        ):
            messages.error(request, "This AI suggestion does not belong to this request.")
            return redirect("request_detail", reference=reference)
        if suggestion.get("status") != "pending":
            messages.error(request, "This AI suggestion has already been decided.")
            return redirect("request_detail", reference=reference)
        if action != "reject" and suggestion.get("medical_advice_flag") is not False:
            messages.error(request, "This suggestion cannot be applied. Triage this request by hand.")
            return redirect("request_detail", reference=reference)

        # Approve and reject have no JSON body; edit sends only corrected fields.
        kwargs = {"json": payload} if action == "edit" else {}
        result = post(f"{path}/{action}", **kwargs)
        result.raise_for_status()
        if result.status_code != 200:
            raise requests.RequestException("Unexpected AI decision response")
        messages.success(request, {
            "approve": "AI suggestion approved.",
            "edit": "AI suggestion edited and accepted.",
            "reject": "AI suggestion rejected.",
        }[action])
    except requests.HTTPError as exc:
        _ai_http_error(request, exc)
    except (requests.RequestException, ValueError):
        logger.warning("AI decision unavailable for suggestion %s", suggestion_id, exc_info=True)
        messages.error(
            request,
            "The AI decision could not be confirmed. Review the latest details before retrying.",
        )
    return redirect("request_detail", reference=reference)


def request_create(request):
    """Display and process the create support request form."""

    errors = []
    residents = []
    areas = []

    try:
        residents_response = get("/api/residents/")
        residents_response.raise_for_status()
        residents = residents_response.json()

        areas_response = get("/api/areas/")
        areas_response.raise_for_status()
        areas = areas_response.json()

    except requests.RequestException:
        logger.warning("Could not load residents or areas", exc_info=True)
        errors.append(
            "Could not load resident or area information. "
            "Please check that the Flask API is running."
        )

    if request.method == "POST" and not errors:
        add_new_resident = request.POST.get("add_new_resident") == "yes"

        # Create a resident first if the staff member chose that option.
        resident_id = request.POST.get("resident_id", "")

        if add_new_resident:
            resident_data = {
                "display_name": request.POST.get("new_resident_name", "").strip(),
                "contact_phone": request.POST.get("new_resident_phone", "").strip()
                or None,
                "postcode": request.POST.get("new_resident_postcode", "").strip()
                or None,
            }

            if not resident_data["display_name"]:
                errors.append("Please enter the new resident's name.")

            if not errors:
                try:
                    resident_response = post(
                        "/api/residents/",
                        json=resident_data,
                    )
                    resident_response.raise_for_status()
                    resident_id = resident_response.json()["id"]

                except requests.HTTPError:
                    logger.warning("Flask rejected the new resident", exc_info=True)
                    errors.append("The new resident could not be saved.")

                except (requests.RequestException, ValueError, KeyError):
                    logger.warning("Could not create new resident", exc_info=True)
                    errors.append("The resident service is currently unavailable.")

        elif not resident_id:
            errors.append("Please select a resident or add a new one.")

        data = {
            "description": request.POST.get("description", "").strip(),
            "category": request.POST.get("category", ""),
            "resident_id": resident_id,
            "area_id": request.POST.get("area_id") or None,
            "operational_priority": request.POST.get("operational_priority", "normal"),
            "status": request.POST.get("status", "pending"),
        }

        # if not data["reference"]:
        #     errors.append("Please enter a request reference.")

        if not data["description"]:
            errors.append("Please enter a description.")

        if data["category"] not in [value for value, label in CATEGORIES]:
            errors.append("Please select a valid category.")

        if data["operational_priority"] not in [value for value, label in PRIORITIES]:
            errors.append("Please select a valid priority.")

        if data["status"] not in [value for value, label in STATUSES]:
            errors.append("Please select a valid status.")

        try:
            data["resident_id"] = int(data["resident_id"])
        except (TypeError, ValueError):
            errors.append("Please select a valid resident.")

        if data["area_id"] is not None:
            try:
                data["area_id"] = int(data["area_id"])
            except (TypeError, ValueError):
                errors.append("Please select a valid area.")

        if not errors:
            try:
                response = post("/api/requests/", json=data)
                response.raise_for_status()

                created_request = response.json()
                print(created_request)
                return redirect(
                    "request_detail",
                    reference=created_request["reference"],
                )

            except requests.HTTPError:
                logger.warning(
                    "Flask rejected the new support request",
                    exc_info=True,
                )
                errors.append(
                    "The support request could not be created. "
                    "Please check the information and try again."
                )

            except requests.RequestException:
                logger.warning(
                    "Could not submit support request",
                    exc_info=True,
                )
                errors.append("The support request service is currently unavailable.")

    return render(
        request,
        "dashboard/requests/create.html",
        {
            "residents": residents,
            "areas": areas,
            "categories": CATEGORIES,
            "priorities": PRIORITIES,
            "statuses": STATUSES,
            "errors": errors,
        },
    )


def request_edit(request, reference):
    """Display and process the edit support request form."""

    errors = []
    support_request = None
    areas = []

    try:
        response = get(f"/api/requests/{reference}")
        response.raise_for_status()
        support_request = response.json()

        areas_response = get("/api/areas/")
        areas_response.raise_for_status()
        areas = areas_response.json()

    except requests.HTTPError as exc:
        logger.warning(
            "Could not retrieve request %s",
            reference,
            exc_info=True,
        )

        if exc.response is not None and exc.response.status_code == 404:
            return render(
                request,
                "dashboard/requests/edit.html",
                {
                    "error": "Support request not found.",
                    "request_id": reference,
                },
                status=404,
            )

        errors.append("Could not retrieve the support request.")

    except requests.RequestException:
        logger.warning("Flask API unavailable", exc_info=True)
        errors.append("The support request service is currently unavailable.")

    if request.method == "POST" and support_request:
        data = {
            "description": request.POST.get("description", "").strip(),
            "category": request.POST.get("category", ""),
            "area_id": request.POST.get("area_id") or None,
            "operational_priority": request.POST.get("operational_priority", ""),
            "status": request.POST.get("status", ""),
        }

        if not data["description"]:
            errors.append("Please enter a description.")

        if data["category"] not in [value for value, label in CATEGORIES]:
            errors.append("Please select a valid category.")

        if data["operational_priority"] not in [value for value, label in PRIORITIES]:
            errors.append("Please select a valid priority.")

        if data["status"] not in [value for value, label in STATUSES]:
            errors.append("Please select a valid status.")

        if data["area_id"] is not None:
            try:
                data["area_id"] = int(data["area_id"])
            except (TypeError, ValueError):
                errors.append("Please select a valid area.")

        if not errors:
            try:
                update_response = patch(
                    f"/api/requests/{reference}",
                    json=data,
                    headers={"X-HTTP-Method-Override": "PATCH"},
                )

                print("DATA SENT TO FLASK:", data)
                print("FLASK STATUS:", update_response.status_code)
                print("FLASK RESPONSE:", update_response.text)
                # Use the actual PATCH method rather than method override.
                update_response.raise_for_status()

                return redirect(
                    "request_detail",
                    reference,
                )

            except requests.RequestException:
                logger.warning(
                    "Could not update support request %s",
                    reference,
                    exc_info=True,
                )
                errors.append("The support request could not be updated.")

        # Preserve submitted values when validation fails.
        support_request.update(data)

    return render(
        request,
        "dashboard/requests/edit.html",
        {
            "support_request": support_request,
            "areas": areas,
            "categories": CATEGORIES,
            "priorities": PRIORITIES,
            "statuses": STATUSES,
            "errors": errors,
        },
    )


def request_delete(request, reference):
    """Delete an existing support request."""

    if request.method == "POST":
        try:
            response = delete(f"/api/requests/{reference}")
            response.raise_for_status()
            return redirect("request_dashboard")

        except requests.HTTPError as exc:
            logger.warning(
                "Could not delete support request %s: %s",
                reference,
                exc,
            )
            error = "Could not delete this support request."

        except requests.RequestException:
            logger.warning(
                "Flask API unavailable while deleting request %s",
                reference,
                exc_info=True,
            )
            error = "The support request service is currently unavailable."

        return render(
            request,
            "dashboard/requests/delete_error.html",
            {"reference": reference, "error": error},
        )

    return redirect("request_detail", reference)


def cooling_centre_dashboard(request):
    centres_response = get("/api/centres/")
    areas_response = get("/api/areas/")

    centres = []
    areas_by_id = {}

    if centres_response.ok:
        centres = centres_response.json()

    if areas_response.ok:
        areas = areas_response.json()
        areas_by_id = {area["id"]: area.get("name", "Unknown area") for area in areas}

    for centre in centres:
        centre["area_name"] = areas_by_id.get(
            centre.get("area_id"),
            "Unknown area",
        )

    return render(
        request,
        "dashboard/cooling_centres/dashboard.html",
        {"centres": centres},
    )


def cooling_centre_create(request):
    areas_response = get("/api/areas/")
    areas = areas_response.json() if areas_response.ok else []
    errors = []

    if request.method == "POST":
        name = request.POST.get("name", "").strip()
        location = request.POST.get("location", "").strip()
        status = request.POST.get("status", "open")
        capacity_value = request.POST.get("capacity", "").strip()
        add_new_area = request.POST.get("add_new_area") == "yes"

        try:
            capacity = int(capacity_value)
            if capacity < 1:
                raise ValueError
        except ValueError:
            errors.append("Enter a capacity of at least 1.")
            capacity = None

        area_id = None

        if add_new_area:
            new_area_name = request.POST.get("new_area_name", "").strip()

            if not new_area_name:
                errors.append("Enter a name for the new area.")
            else:
                area_response = post(
                    "/api/areas/",
                    json={"name": new_area_name},
                )

                if area_response.status_code == 201:
                    area_id = area_response.json()["id"]
                else:
                    try:
                        errors.append(
                            area_response.json().get(
                                "message",
                                "Could not create the area.",
                            )
                        )
                    except ValueError:
                        errors.append("Could not create the area.")
        else:
            area_id_value = request.POST.get("area_id", "").strip()

            try:
                area_id = int(area_id_value)
            except (TypeError, ValueError):
                errors.append("Select an area.")

        if not name:
            errors.append("Enter a cooling-centre name.")

        if not location:
            errors.append("Enter the centre location.")

        if not errors:
            centre_response = post(
                "/api/centres/",
                json={
                    "name": name,
                    "location": location,
                    "status": status,
                    "capacity": capacity,
                    "area_id": area_id,
                },
            )

            if centre_response.status_code == 201:
                return redirect("cooling_centre_dashboard")

            try:
                errors.append(
                    centre_response.json().get(
                        "message",
                        "Could not create the cooling centre.",
                    )
                )
            except ValueError:
                errors.append("Could not create the cooling centre.")

        # Refresh the list so a newly-created area appears in the dropdown.
        areas_response = get("/api/areas/")
        areas = areas_response.json() if areas_response.ok else []

    return render(
        request,
        "dashboard/cooling_centres/create.html",
        {
            "areas": areas,
            "errors": errors,
            "form_data": request.POST,
        },
    )

def booking_create(request):
    """Display and process bookings from the main navigation."""

    centres = []
    available_requests = []
    booking_form_error = None

    try:
        # Retrieve cooling centres.
        centres_response = get("/api/centres/")
        centres_response.raise_for_status()
        all_centres = centres_response.json()

        # Retrieve support requests.
        requests_response = get("/api/requests/")
        requests_response.raise_for_status()
        support_requests = requests_response.json()

        # Retrieve existing bookings to prevent duplicate active bookings.
        bookings_response = get("/api/bookings/")
        bookings_response.raise_for_status()
        all_bookings = bookings_response.json()

        if not all(
            isinstance(data, list)
            for data in (all_centres, support_requests, all_bookings)
        ):
            raise ValueError("Unexpected API response format.")

        active_statuses = {
            "pending",
            "approved",
            "flagged",
        }

        active_request_ids = {
            booking["request_id"]
            for booking in all_bookings
            if booking.get("status") in active_statuses
        }

        # Only open centres with available capacity can be selected.
        centres = [
            centre
            for centre in all_centres
            if centre.get("status") == "open"
            and centre.get("free_places", 0) > 0
        ]

        # Only eligible cooling-space requests without an active booking.
        available_requests = [
            item
            for item in support_requests
            if item.get("category") == "cooling_space"
            and item.get("status") in {"pending", "in_progress"}
            and item.get("id") not in active_request_ids
        ]

    except requests.HTTPError:
        logger.warning(
            "Could not retrieve information for booking creation.",
            exc_info=True,
        )
        booking_form_error = (
            "Could not retrieve booking information. Please try again."
        )

    except (
        requests.RequestException,
        ValueError,
        TypeError,
        KeyError,
    ):
        logger.warning(
            "Booking creation service unavailable or returned invalid data.",
            exc_info=True,
        )
        booking_form_error = (
            "The booking service is currently unavailable."
        )

    # Process booking submission.
    if request.method == "POST":

        if booking_form_error:
            messages.error(request, booking_form_error)
            return redirect("booking_create")

        try:
            request_id = int(request.POST.get("request_id", ""))
            centre_id = int(request.POST.get("centre_id", ""))

            if request_id < 1 or centre_id < 1:
                raise ValueError

        except (TypeError, ValueError):
            messages.error(
                request,
                "Please select a valid support request and cooling centre.",
            )
            return redirect("booking_create")

        eligible_request_ids = {
            item["id"] for item in available_requests
        }

        available_centre_ids = {
            centre["id"] for centre in centres
        }

        if request_id not in eligible_request_ids:
            messages.error(
                request,
                "The selected support request is no longer eligible for booking.",
            )
            return redirect("booking_create")

        if centre_id not in available_centre_ids:
            messages.error(
                request,
                "The selected cooling centre is unavailable or has no free places.",
            )
            return redirect("booking_create")

        try:
            response = post(
                "/api/bookings/",
                json={
                    "request_id": request_id,
                    "centre_id": centre_id,
                },
            )
            response.raise_for_status()

            messages.success(
                request,
                "Booking created successfully.",
            )

        except requests.HTTPError as exc:

            status_code = (
                exc.response.status_code
                if exc.response is not None
                else None
            )

            error_messages = {
                400: "The selected support request is invalid.",
                401: "Authentication is required to create a booking.",
                403: "You are not authorised to create a booking.",
                404: "The support request or cooling centre was not found.",
                409: "The cooling centre is closed or has reached full capacity.",
            }

            messages.error(
                request,
                error_messages.get(
                    status_code,
                    "The booking could not be created.",
                ),
            )

            logger.warning(
                "Booking creation failed for request %s and centre %s.",
                request_id,
                centre_id,
                exc_info=True,
            )

        except requests.RequestException:
            logger.warning(
                "Booking API unavailable.",
                exc_info=True,
            )

            messages.error(
                request,
                "The booking service is currently unavailable.",
            )

        return redirect("booking_create")

    return render(
        request,
        "dashboard/bookings/create.html",
        {
            "centres": centres,
            "available_requests": available_requests,
            "booking_form_error": booking_form_error,
        },
    )

def cooling_centre_details(request, centre_id):
    """Display cooling centre details, bookings and available requests."""

    centre = None
    error = None
    bookings = []
    bookings_error = None
    booking_form_error = None
    available_requests = []

    try:
        response = get(f"/api/centres/{centre_id}")
        response.raise_for_status()
        centre = response.json()

        areas_response = get("/api/areas/")
        areas_response.raise_for_status()
        areas = areas_response.json()

        area_names = {
            area["id"]: area.get("name", "Unknown area")
            for area in areas
        }

        centre["area_name"] = area_names.get(
            centre.get("area_id"),
            "Not specified",
        )

    except requests.HTTPError as exc:
        logger.warning(
            "Could not retrieve cooling centre %s: %s",
            centre_id,
            exc,
        )

        if exc.response is not None and exc.response.status_code == 404:
            error = "Cooling centre not found."
        else:
            error = "Could not retrieve this cooling centre."

    except requests.RequestException:
        logger.warning(
            "Flask API unavailable for cooling centre %s",
            centre_id,
            exc_info=True,
        )
        error = "The cooling centre service is currently unavailable."

    if centre is not None and error is None:
        bookings = centre.get("bookings", [])

        # Retrieve support requests, even when no bookings exist.
        try:
            requests_response = get("/api/requests/")
            requests_response.raise_for_status()
            support_requests = requests_response.json()

            requests_by_id = {
                item["id"]: item
                for item in support_requests
            }

            for booking in bookings:
                booking["support_request"] = requests_by_id.get(
                    booking["request_id"]
                )

        except (requests.RequestException, ValueError, KeyError):
            logger.warning(
                "Could not retrieve support requests for centre %s",
                centre_id,
                exc_info=True,
            )

            if bookings:
                bookings_error = (
                    "Could not retrieve the linked support request details."
                )

            booking_form_error = (
                "Could not retrieve support requests for booking creation."
            )

        else:
            # Exclude requests which already have an active booking.
            try:
                all_bookings_response = get("/api/bookings/")
                all_bookings_response.raise_for_status()
                all_bookings = all_bookings_response.json()

                active_statuses = {
                    "pending",
                    "approved",
                    "flagged",
                }

                active_request_ids = {
                    booking["request_id"]
                    for booking in all_bookings
                    if booking.get("status") in active_statuses
                }

                available_requests = [
                    item
                    for item in support_requests
                    if item.get("category") == "cooling_space"
                    and item.get("status") in {
                        "pending",
                        "in_progress",
                    }
                    and item.get("id") not in active_request_ids
                ]

            except (requests.RequestException, ValueError, KeyError):
                logger.warning(
                    "Could not retrieve existing bookings for centre %s",
                    centre_id,
                    exc_info=True,
                )

                booking_form_error = (
                    "Could not check existing bookings. "
                    "Please try again later."
                )

    booked_places = (
        centre["capacity"] - centre["free_places"]
        if centre is not None and error is None
        else 0
    )

    return render(
        request,
        "dashboard/cooling_centres/details.html",
        {
            "centre_id": centre_id,
            "centre": centre,
            "error": error,
            "bookings": bookings,
            "bookings_error": bookings_error,
            "booked_places": booked_places,
            "statuses": STATUSES,
            "available_requests": available_requests,
            "booking_form_error": booking_form_error,
        },
    )


@require_POST
def cooling_centre_create_booking(request, centre_id):
    """Create a booking for an eligible cooling-space support request."""

    raw_request_id = request.POST.get("request_id", "").strip()

    try:
        request_id = int(raw_request_id)

        if request_id < 1:
            raise ValueError

    except (TypeError, ValueError):
        messages.error(
            request,
            "Please select a valid support request.",
        )
        return redirect("cooling_centre_details", centre_id)

    try:
        response = post(
            "/api/bookings/",
            json={
                "request_id": request_id,
                "centre_id": centre_id,
            },
        )
        response.raise_for_status()

        messages.success(
            request,
            "Booking created successfully.",
        )

    except requests.HTTPError as exc:
        status_code = (
            exc.response.status_code
            if exc.response is not None
            else None
        )

        error_messages = {
            400: "The selected support request is invalid.",
            401: "Authentication is required to create a booking.",
            403: "You are not authorised to create a booking.",
            404: "The support request or cooling centre was not found.",
            409: "The cooling centre is closed or has reached full capacity.",
        }

        messages.error(
            request,
            error_messages.get(
                status_code,
                "The booking could not be created.",
            ),
        )

        logger.warning(
            "Booking creation failed for centre %s and request %s",
            centre_id,
            request_id,
            exc_info=True,
        )

    except requests.RequestException:
        logger.warning(
            "Booking API unavailable for centre %s",
            centre_id,
            exc_info=True,
        )

        messages.error(
            request,
            "The booking service is currently unavailable.",
        )

    return redirect("cooling_centre_details", centre_id)


@require_POST
def cooling_centre_update_request_status(
    request, centre_id, booking_id
):
    """Update the status of a support request linked to a centre booking."""

    status = request.POST.get("status", "")

    if status not in [value for value, label in STATUSES]:
        messages.error(request, "Please select a valid request status.")
        return redirect("cooling_centre_details", centre_id)

    try:
        response = get(f"/api/centres/{centre_id}")
        response.raise_for_status()
        centre = response.json()

        booking = next(
            (
                item for item in centre.get("bookings", [])
                if item["id"] == booking_id
            ),
            None,
        )

        if booking is None:
            messages.error(
                request,
                "This booking does not belong to the cooling centre.",
            )
            return redirect("cooling_centre_details", centre_id)

        request_id = booking["request_id"]

        update_response = patch(
            f"/api/requests/id/{request_id}",
            json={"status": status},
        )
        update_response.raise_for_status()

        messages.success(
            request,
            "Support request status updated successfully.",
        )

    except requests.RequestException:
        logger.warning(
            "Could not update request status for booking %s",
            booking_id,
            exc_info=True,
        )
        messages.error(
            request,
            "The support request status could not be updated.",
        )

    return redirect("cooling_centre_details", centre_id)


def cooling_centre_edit(request, centre_id):
    """Display and process the edit cooling centre form."""

    errors = []
    centre = None
    areas = []

    try:
        response = get(f"/api/centres/{centre_id}")
        response.raise_for_status()
        centre = response.json()

        areas_response = get("/api/areas/")
        areas_response.raise_for_status()
        areas = areas_response.json()

    except requests.HTTPError as exc:
        logger.warning(
            "Could not retrieve cooling centre %s: %s",
            centre_id,
            exc,
            exc_info=True,
        )

        if exc.response is not None and exc.response.status_code == 404:
            return render(
                request,
                "dashboard/cooling-centre/edit.html",
                {
                    "centre_id": centre_id,
                    "error": "Cooling centre not found.",
                    "statuses": STATUSES,
                },
                status=404,
            )

        errors.append("Could not retrieve the cooling centre.")

    except requests.RequestException:
        logger.warning(
            "Flask API unavailable for cooling centre %s",
            centre_id,
            exc_info=True,
        )
        errors.append("The cooling centre service is currently unavailable.")

    if request.method == "POST" and centre:
        data = {
            "name": request.POST.get("name", "").strip(),
            "location": request.POST.get("location", "").strip(),
            "status": request.POST.get("status", ""),
            "capacity": request.POST.get("capacity", "").strip(),
        }

        add_new_area = request.POST.get("add_new_area") == "yes"
        area_id_value = request.POST.get("area_id", "").strip()
        new_area_name = request.POST.get("new_area_name", "").strip()

        if not data["name"]:
            errors.append("Enter a cooling-centre name.")

        if not data["location"]:
            errors.append("Enter the centre location.")

        if data["status"] not in ["open", "closed"]:
            errors.append("Select a valid status.")

        try:
            data["capacity"] = int(data["capacity"])
            if data["capacity"] < 1:
                raise ValueError
        except (TypeError, ValueError):
            errors.append("Enter a capacity of at least 1.")

        if add_new_area:
            if not new_area_name:
                errors.append("Enter a name for the new area.")
        else:
            try:
                data["area_id"] = int(area_id_value)
            except (TypeError, ValueError):
                errors.append("Select an area.")

        # Only create the new area after the centre fields pass validation.
        if not errors and add_new_area:
            try:
                area_response = post(
                    "/api/areas/",
                    json={"name": new_area_name},
                )
                area_response.raise_for_status()
                data["area_id"] = area_response.json()["id"]

            except requests.HTTPError:
                logger.warning("Flask rejected the new area", exc_info=True)
                errors.append("The new area could not be created.")

            except (requests.RequestException, ValueError, KeyError):
                logger.warning("Could not create the new area", exc_info=True)
                errors.append("The area service is currently unavailable.")

        if not errors:
            try:
                update_response = patch(
                    f"/api/centres/{centre_id}",
                    json=data,
                )
                update_response.raise_for_status()

                return redirect("cooling_centre_details", centre_id=centre_id)

            except requests.HTTPError:
                logger.warning(
                    "Flask rejected update for cooling centre %s",
                    centre_id,
                    exc_info=True,
                )
                errors.append("The cooling centre could not be updated.")

            except requests.RequestException:
                logger.warning(
                    "Could not update cooling centre %s",
                    centre_id,
                    exc_info=True,
                )
                errors.append("The cooling centre service is currently unavailable.")

        # Preserve submitted values when validation or saving fails.
        centre.update(data)
        centre["add_new_area"] = add_new_area
        centre["new_area_name"] = new_area_name

        # Reload areas in case a new area was created.
        try:
            areas_response = get("/api/areas/")
            areas_response.raise_for_status()
            areas = areas_response.json()
        except requests.RequestException:
            logger.warning("Could not reload areas", exc_info=True)

    return render(
        request,
        "dashboard/cooling_centres/edit.html",
        {
            "centre": centre,
            "areas": areas,
            "errors": errors,
        },
    )
