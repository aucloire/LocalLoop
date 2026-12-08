from dataclasses import replace
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from fastapi.testclient import TestClient

from localloop_context.main import app
from localloop_context.service import IntegrationCache


FACILITY = {
    "id": "fac-bandung-lapangan", "name": "Lapangan Basket Cempaka", "type": "sports_field",
    "address": "Jl. Cempaka No. 10, Bandung", "location": {"lat": -6.9175, "lon": 107.6191},
    "status": "open", "detail_url": None, "updated_at": "2026-12-08T09:00:00+07:00",
}
FACILITY_PATH = "/api/context/facilities/" + FACILITY["id"]
START = datetime(2026, 12, 9, 2, tzinfo=UTC)
END = START + timedelta(hours=2)
WINDOW = {"start": START.isoformat(), "end": END.isoformat()}
PLANNING_PARAMS = {**WINDOW, "lat": -6.9175, "lon": 107.6191}
PLANNING = {
    "location": FACILITY["location"], "generated_at": "2026-12-08T02:00:00Z",
    "timezone": "UTC", "rain_mode": "B", "resolution_minutes": 60,
    "warning_status": "unavailable", "warnings": [],
    "periods": [{"start": START.isoformat(), "end": (START + timedelta(hours=1)).isoformat(),
                 "levels": {"rain": None, "heat": 1, "uv": 0, "air": None},
                 "indicators": [{"type": "apparent_temperature", "value": 28, "unit": "°C",
                                 "status": "available", "source": "demo", "updated_at": "2026-12-08T02:00:00Z"}]}],
}
AVAILABILITY = {
    "facility_id": FACILITY["id"], "updated_at": FACILITY["updated_at"],
    "slots": [{"unit_id": "unit-a", "start": START.isoformat(),
               "end": (START + timedelta(hours=1)).isoformat(), "status": "available", "remaining_capacity": 8}],
}
TOKEN = {"Authorization": "Bearer local-user-token"}


@pytest.fixture
def api(monkeypatch):
    for key, value in {
        "LOCALLOOP_API_BASE_URL": "https://localloop.test", "AERIVA_BASE_URL": "https://aeriva.test",
        "COURTSLOT_BASE_URL": "https://courtslot.test", "LOCALLOOP_AERIVA_API_KEY": "aeriva-secret",
        "LOCALLOOP_COURTSLOT_API_KEY": "courtslot-secret",
    }.items():
        monkeypatch.setenv(key, value)
    state = {"calls": [], "auth_status": 200, "role": "organizer", "partner_status": 200,
             "partner_headers": {}, "facility": FACILITY, "items": [FACILITY],
             "availability": AVAILABILITY, "planning": PLANNING}

    def respond(request):
        state["calls"].append(request)
        if request.url.host == "localloop.test":
            assert request.url.path == "/api/auth/me"
            assert "X-API-Key" not in request.headers
            return httpx.Response(state["auth_status"], json={"id": "owner", "role": state["role"]})
        assert "Authorization" not in request.headers
        if request.url.host == "courtslot.test":
            assert request.headers["X-API-Key"] == "courtslot-secret"
            path = request.url.path
            if path.endswith("/availability"):
                body = state["availability"]
            elif path.endswith("/facilities"):
                body = {"items": state["items"], "next_cursor": "opaque-next" if state["items"] else None}
            else:
                body = state["facility"]
        else:
            assert request.url.host == "aeriva.test"
            assert request.headers["X-API-Key"] == "aeriva-secret"
            body = state["planning"]
        return httpx.Response(state["partner_status"], json=body, headers=state["partner_headers"])

    with TestClient(app) as client:
        client.app.state.upstream = httpx.AsyncClient(transport=httpx.MockTransport(respond))
        yield client, state


def calls(state):
    return [request for request in state["calls"] if request.url.host != "localloop.test"]


def test_facility_filters_and_pagination(api):
    client, state = api
    params = {"city": "Bandung", "type": "sports_field", "lat": -6.9175, "lon": 107.6191,
              "radius_km": 5, "limit": 10, "cursor": "opaque-cursor"}
    response = client.get("/api/context/facilities", headers=TOKEN, params=params)
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "available" and body["source"] == "courtslot"
    assert body["data"]["items"][0]["id"] == FACILITY["id"]
    assert body["data"]["next_cursor"] == "opaque-next"
    assert dict(calls(state)[0].url.params) == {k: str(v) if not isinstance(v, float) else str(v) for k, v in params.items()} | {"radius_km": "5.0"}
    assert "courtslot-secret" not in response.text
    assert client.get("/api/context/facilities", headers=TOKEN, params=params).json()["cached"]
    assert len(calls(state)) == 1


def test_empty_facilities_are_not_an_outage(api):
    client, state = api
    state["items"] = []
    assert client.get("/api/context/facilities", headers=TOKEN).json()["data"] == {"items": [], "next_cursor": None}


def test_detail_and_availability_keep_capacity_semantics(api):
    client, state = api
    state["role"] = "participant"
    assert client.get(FACILITY_PATH, headers=TOKEN).json()["data"]["id"] == FACILITY["id"]
    response = client.get(FACILITY_PATH + "/availability", headers=TOKEN, params=WINDOW)
    assert response.status_code == 200
    assert response.json()["data"]["slots"][0]["remaining_capacity"] == 8
    assert calls(state)[-1].url.params["start"] == START.isoformat()
    assert calls(state)[-1].url.path.endswith("/availability")


@pytest.mark.parametrize("params", [{"lat": 0}, {"radius_km": 1}, {"lat": 91, "lon": 0}, {"limit": 101}])
def test_invalid_facility_filters_never_reach_provider(api, params):
    client, state = api
    assert client.get("/api/context/facilities", headers=TOKEN, params=params).status_code in (400, 422)
    assert not calls(state)


@pytest.mark.parametrize("end", [START, START + timedelta(days=32)])
def test_invalid_availability_window_never_reaches_provider(api, end):
    client, state = api
    assert client.get(FACILITY_PATH + "/availability", headers=TOKEN,
                      params={**WINDOW, "end": end.isoformat()}).status_code == 400
    assert not calls(state)


@pytest.mark.parametrize("status, reason, attempts", [(401, "courtslot_auth_failed", 1),
    (429, "courtslot_rate_limited", 1), (503, "courtslot_unavailable", 2)])
def test_provider_failures_are_nonblocking(api, status, reason, attempts):
    client, state = api
    state["partner_status"] = status
    state["partner_headers"] = {"Retry-After": "30"}
    response = client.get("/api/context/facilities", headers=TOKEN)
    assert response.status_code == 200
    assert response.json()["reason"] == reason
    assert response.json()["data"] is None
    if status == 429:
        assert response.json()["retry_after_seconds"] == 30
    assert len(calls(state)) == attempts


def test_not_found_and_invalid_provider_data(api):
    client, state = api
    state["partner_status"] = 404
    assert client.get(FACILITY_PATH, headers=TOKEN).status_code == 404
    state["partner_status"] = 200
    state["facility"] = {**FACILITY, "id": "wrong-facility"}
    assert client.get(FACILITY_PATH, headers=TOKEN).json()["reason"] == "invalid_courtslot_response"
    state["availability"] = {**AVAILABILITY, "slots": [{**AVAILABILITY["slots"][0], "remaining_capacity": -1}]}
    assert client.get(FACILITY_PATH + "/availability", headers=TOKEN, params=WINDOW).json()["reason"] == "invalid_courtslot_response"


def test_missing_key_never_contacts_provider(api):
    client, state = api
    client.app.state.settings = replace(client.app.state.settings, courtslot_api_key=None)
    assert client.get("/api/context/facilities", headers=TOKEN).json()["reason"] == "courtslot_key_not_configured"
    assert not calls(state)


def test_no_store_and_empty_slots(api):
    client, state = api
    state["partner_headers"] = {"Cache-Control": "no-store"}
    state["availability"] = {**AVAILABILITY, "slots": []}
    for _ in range(2):
        body = client.get(FACILITY_PATH + "/availability", headers=TOKEN, params=WINDOW).json()
        assert body["status"] == "available" and not body["cached"] and body["data"]["slots"] == []
    assert len(calls(state)) == 2


def test_planning_data_before_publication(api):
    client, state = api
    state["partner_headers"] = {"Cache-Control": "no-store"}
    response = client.get("/api/context/planning/environment/planning-data", headers=TOKEN, params=PLANNING_PARAMS)
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "available" and "event_id" not in body
    assert body["data"]["warning_status"] == "unavailable"
    assert body["data"]["periods"][0]["levels"]["rain"] is None
    assert calls(state)[0].url.path == "/api/v1/environment/planning-data"
    assert calls(state)[0].url.params["end"] == END.isoformat()
    assert response.headers["Cache-Control"] == "no-store"


def test_forecast_out_of_range_and_invalid_window(api):
    client, state = api
    url = "/api/context/planning/environment/assessment"
    assert client.get(url, headers=TOKEN, params={**PLANNING_PARAMS, "end": (START + timedelta(days=6)).isoformat()}).status_code == 400
    assert not calls(state)
    state["partner_status"] = 422
    assert client.get(url, headers=TOKEN, params=PLANNING_PARAMS).json()["reason"] == "forecast_out_of_range"


def test_access_control_and_no_token_forwarding(api):
    client, state = api
    assert client.get("/api/context/facilities").status_code == 401
    assert not state["calls"]
    state["auth_status"] = 401
    assert client.get("/api/context/facilities", headers=TOKEN).status_code == 401
    state["auth_status"] = 503
    assert client.get("/api/context/facilities", headers=TOKEN).status_code == 503
    state["auth_status"] = 200
    state["role"] = "participant"
    assert client.get("/api/context/planning/environment/assessment", headers=TOKEN, params=PLANNING_PARAMS).status_code == 403
    assert not calls(state)
    assert all(req.headers["Authorization"] == TOKEN["Authorization"] for req in state["calls"])


def test_user_quota_and_provider_attempt_quota(api):
    client, state = api
    for _ in range(15):
        assert client.get("/api/context/facilities", headers=TOKEN).status_code == 200
    assert client.get("/api/context/facilities", headers=TOKEN).status_code == 429
    assert len(calls(state)) == 1
    cache = IntegrationCache()
    assert all(cache.reserve_attempt("aeriva") for _ in range(50))
    assert not cache.reserve_attempt("aeriva")
    assert cache.reserve_attempt("courtslot")


def test_exhausted_provider_budget_does_not_make_network_request(api):
    client, state = api
    for _ in range(50):
        assert client.app.state.cache.reserve_attempt("courtslot")
    body = client.get("/api/context/facilities", headers=TOKEN).json()
    assert body["reason"] == "courtslot_rate_limited"
    assert not calls(state)
