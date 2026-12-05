"""Phase 11: geographical aggregation, privacy and independent failure handling."""
import json
import re

import pytest
from django.contrib.auth.models import Group, User
from django.urls import reverse

from dashboard import api_client
from dashboard.geography import aggregate, areas_from, centres_from, requests_from

AREAS = [{"id": 1, "name": "Bolton"}, {"id": 2, "name": "Farnworth"}, {"id": 3, "name": "Other area"}]


def req(ref, area, status="pending", priority="normal"):
    return {"reference": ref, "area_id": area, "status": status, "operational_priority": priority,
            "resident_name": "PRIVATE-RESIDENT", "description": "PRIVATE-DESCRIPTION", "postcode": "PRIVATE-POSTCODE"}


def centre(id, name, area, capacity, free, status="open"):
    return {"id": id, "name": name, "area_id": area, "capacity": capacity, "free_places": free, "status": status}


REQUESTS = [req("HS-PRIVATE-1", 1, priority="urgent"), req("HS-PRIVATE-2", 1, "completed", "urgent"),
            req("HS-PRIVATE-3", 2, "in_progress", "high"), req("HS-PRIVATE-4", None), req("HS-PRIVATE-5", 999)]
CENTRES = [centre(1, "HeatShield Central", 1, 20, 4), centre(2, "HeatShield Community", 2, 15, 11),
           centre(3, "HeatShield North", 1, 10, 10, "closed"), centre(4, "Other centre", 3, 10, 0)]


def test_aggregate_counts_and_unknown_areas():
    totals, areas, centres = aggregate(areas_from(AREAS), requests_from(REQUESTS), centres_from(CENTRES))
    assert totals == {"outstanding": 4, "urgent": 1, "open_centres": 3, "available": 15}
    by_id = {a["id"]: a for a in areas}
    assert by_id[1]["total"] == 2 and by_id[1]["outstanding"] == 1
    assert by_id[None]["outstanding"] == 2 and by_id[None]["point"] is None
    assert by_id[3]["point"] is None
    assert {c["id"]: c["colour"] for c in centres} == {1: "near", 2: "open", 3: "closed", 4: "full"}
    assert sum(c["point"] is not None for c in centres) == 3


def test_selected_area_and_closed_capacity():
    totals, areas, centres = aggregate(areas_from(AREAS), requests_from(REQUESTS), centres_from(CENTRES), 1)
    assert totals == {"outstanding": 1, "urgent": 1, "open_centres": 1, "available": 4}
    assert [a["id"] for a in areas] == [1]
    assert {c["id"] for c in centres} == {1, 3}


def test_over_capacity_and_zero_capacity():
    data = centres_from([centre(1, "A", 1, 10, -2), centre(2, "B", 1, 0, 0)])
    assert [c["label"] for c in data] == ["Over capacity", "No capacity"]
    assert aggregate({1: "Bolton"}, [], data)[0]["available"] == 0


def test_empty_is_not_unavailable():
    totals, areas, centres = aggregate({}, [], [])
    assert all(value == 0 for value in totals.values())
    assert areas == centres == []
    totals, areas, centres = aggregate(None, None, None)
    assert all(value is None for value in totals.values())


@pytest.mark.parametrize("bad", [None, {}, [{"id": True, "name": "Bolton"}], AREAS + AREAS])
def test_invalid_areas(bad):
    with pytest.raises((ValueError, KeyError, TypeError)):
        areas_from(bad)


@pytest.mark.parametrize("bad", [None, [req("HS-1", 1, "unknown")], REQUESTS + REQUESTS, [req("HS-1", True)]])
def test_invalid_requests(bad):
    with pytest.raises((ValueError, KeyError, TypeError)):
        requests_from(bad)


@pytest.mark.parametrize("bad", [None, [centre(1, "A", 1, 10, 11)], [centre(1, "A", 1, 10, True)], CENTRES + CENTRES])
def test_invalid_centres(bad):
    with pytest.raises((ValueError, KeyError, TypeError)):
        centres_from(bad)


@pytest.fixture
def geography_client(client, db, monkeypatch):
    user = User.objects.create_user("geography_coordinator")
    user.groups.add(Group.objects.get_or_create(name="coordinator")[0])
    client.force_login(user)
    answers = {"/api/areas/": AREAS, "/api/requests/": REQUESTS, "/api/centres/": CENTRES}
    def get_json(path):
        value = answers[path]
        if isinstance(value, Exception):
            raise value
        return value
    monkeypatch.setattr(api_client, "get_json", get_json)
    return client, answers


def test_page_links_and_private_data_exclusion(geography_client):
    client, _ = geography_client
    response = client.get(reverse("geography"))
    assert response.status_code == 200
    page = response.content.decode()
    assert "Geographical Overview" in page and "Demonstration map" in page
    assert reverse("request_dashboard") + "?area_id=1" in page
    assert reverse("cooling_centre_details", args=[1]) in page
    assert 'aria-current="page"' in page
    assert "PRIVATE-" not in page
    payload = json.loads(re.search(r'<script id="hs-geo-data" type="application/json">(.*?)</script>', page, re.S).group(1))
    assert len(payload["areas"]) == 2 and len(payload["centres"]) == 3
    assert payload["areas"][0]["outstanding"] == 1


def test_area_filter(geography_client):
    client, _ = geography_client
    response = client.get(reverse("geography"), {"area_id": 2})
    assert response.context["totals"]["available"] == 11
    assert [r["id"] for r in response.context["area_rows"]] == [2]
    assert len(response.context["map_data"]["centres"]) == 1
    assert client.get(reverse("geography"), {"area_id": "999"}).context["filter_error"]


@pytest.mark.parametrize("path,missing,preserved", [
    ("/api/requests/", "outstanding", "available"),
    ("/api/centres/", "available", "outstanding"),
])
def test_independent_failures(geography_client, path, missing, preserved):
    client, answers = geography_client
    answers[path] = api_client.ApiUnavailable("fake outage")
    response = client.get(reverse("geography"))
    assert response.status_code == 200
    assert response.context["totals"][missing] is None
    assert response.context["totals"][preserved] is not None


def test_area_failure_disables_mapping(geography_client):
    client, answers = geography_client
    answers["/api/areas/"] = {"bad": True}
    response = client.get(reverse("geography"))
    assert response.status_code == 200
    assert response.context["has_map"] is False
    assert response.context["totals"]["outstanding"] == 4
    assert response.context["totals"]["available"] == 15


def test_authentication_required(geography_client):
    client, _ = geography_client
    client.logout()
    assert client.get(reverse("geography")).status_code == 302


def test_read_only(geography_client):
    client, _ = geography_client
    assert client.post(reverse("geography")).status_code == 405
