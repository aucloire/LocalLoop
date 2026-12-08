"""AERIVA contract tests using only MockTransport; no partner deployment needed."""
from datetime import datetime

import httpx
import pytest
from fastapi.testclient import TestClient

from localloop_context.main import app
from localloop_context.service import Settings, _safe_base_url


EVENT = {
    "id": 42, "title": "LocalLoop Tennis", "status": "published",
    "event_format": "in_person", "venue_type": "outdoor", "latitude": -6.9175,
    "longitude": 107.6191,
    "starts_at": "2026-12-01T02:00:00Z", "ends_at": "2026-12-01T05:00:00Z",
}
ASSESSMENT = {
    "location": {"lat": -6.9175, "lon": 107.6191},
    "timezone": "Asia/Jakarta", "generated_at": "2026-11-30T18:00:00+07:00",
    "data_status": "partial", "periods": [{
        "start": "2026-12-01T09:00:00+07:00", "end": "2026-12-01T12:00:00+07:00",
        "caution_level": None, "assessment_status": "insufficient_data",
        "indicators": [{"type": "temperature", "value": 24, "unit": "°C", "status": "available", "source": "demo", "updated_at": "2026-11-30T17:00:00+07:00"}],
    }],
}
RECOMMENDATIONS = {
    "location": {"lat": -6.9175, "lon": 107.6191},
    "window": {"start": "2026-12-01T09:00:00+07:00", "end": "2026-12-01T12:00:00+07:00"},
    "status": "insufficient_data", "recommended_period": None, "reasons": [],
    "message": "Insufficient data for a time recommendation.",
    "generated_at": "2026-11-30T18:00:00+07:00",
}


@pytest.fixture
def api(monkeypatch):
    monkeypatch.setenv("LOCALLOOP_API_BASE_URL", "https://localloop.test")
    monkeypatch.setenv("AERIVA_BASE_URL", "https://aeriva.test")
    monkeypatch.setenv("LOCALLOOP_AERIVA_API_KEY", "mock-outbound-secret-owned-by-aeriva")
    state = {"event": EVENT.copy(), "assessment": ASSESSMENT, "recommendations": RECOMMENDATIONS,
             "aeriva_status": 200, "aeriva_calls": [], "localloop_calls": [], "transport_error": False,
             "aeriva_headers": {}, "aeriva_status_once": None}

    def respond(request: httpx.Request) -> httpx.Response:
        if request.url.host == "localloop.test":
            if request.url.path == "/api/auth/me":
                assert request.headers["Authorization"] == "Bearer test-user-token"
                return httpx.Response(200, json={"id": "owner", "role": "organizer"})
            state["localloop_calls"].append(request)
            if state["event"] is None:
                return httpx.Response(404, json={"code": "EVENT_NOT_FOUND"})
            return httpx.Response(200, json=state["event"])
        if request.url.host == "aeriva.test":
            state["aeriva_calls"].append(request)
            if state["transport_error"]:
                raise httpx.ReadTimeout("Simulated upstream timeout")
            kind = request.url.path.rsplit("/", 1)[-1]
            status = state.pop("aeriva_status_once", None)
            return httpx.Response(status if status is not None else state["aeriva_status"],
                                  json=state.get(kind), headers=state["aeriva_headers"])
        raise AssertionError(f"Unexpected network host: {request.url.host}")

    with TestClient(app, headers={"Authorization": "Bearer test-user-token"}) as client:
        client.app.state.upstream = httpx.AsyncClient(transport=httpx.MockTransport(respond))
        yield client, state


def test_assessment_is_server_side_authenticated_with_correct_context(api):
    client, state = api
    response = client.get("/api/context/events/42/assessment")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "insufficient_data"
    assert body["source"] == "aeriva" and body["cached"] is False
    assert body["data"]["data_status"] == "partial"
    assert body["data"]["periods"][0]["caution_level"] is None
    assert body["data"]["periods"][0]["indicators"][0]["unit"] == "°C"
    req = state["aeriva_calls"][0]
    assert req.url.path == "/api/v1/environment/assessment"
    assert req.headers["X-API-Key"] == "mock-outbound-secret-owned-by-aeriva"
    assert req.url.params["lat"] == "-6.9175"
    assert req.url.params["lon"] == "107.6191"
    assert req.url.params["start"].endswith("+00:00")
    assert datetime.fromisoformat(req.url.params["start"]).tzinfo is not None
    assert "X-API-Key" not in state["localloop_calls"][0].headers
    assert "Authorization" not in state["localloop_calls"][0].headers
    assert "mock-outbound-secret-owned-by-aeriva" not in response.text


def test_cached_assessment_avoids_duplicate_aeriva_requests(api):
    client, state = api
    a = client.get("/api/context/events/42/assessment").json()
    b = client.get("/api/context/events/42/assessment").json()
    assert a["cached"] is False
    assert b["cached"] is True
    assert b["data"]["generated_at"] == a["data"]["generated_at"]
    assert len(state["aeriva_calls"]) == 1


def test_recommendations_are_a_separate_aeriva_endpoint(api):
    client, state = api
    response = client.get("/api/context/events/42/recommendations")
    assert response.status_code == 200
    assert response.json()["status"] == "insufficient_data"
    assert response.json()["data"]["recommended_period"] is None
    assert state["aeriva_calls"][0].url.path == "/api/v1/environment/recommendations"


def test_available_caution_is_not_downgraded(api):
    client, state = api
    state["assessment"] = {**ASSESSMENT, "data_status": "available",
        "periods": [{**ASSESSMENT["periods"][0], "caution_level": "moderate", "assessment_status": "available"}]}
    response = client.get("/api/context/events/42/assessment")
    assert response.json()["status"] == "available"
    assert response.json()["data"]["periods"][0]["caution_level"] == "moderate"


@pytest.mark.parametrize("field,value,reason", [
    ("latitude", None, "coordinates_missing"),
    ("starts_at", None, "schedule_missing"),
    ("event_format", "online", "online_event"),
    ("venue_type", "indoor", "indoor_venue"),
])
def test_event_without_applicable_context_skips_upstream(api, field, value, reason):
    client, state = api
    state["event"][field] = value
    response = client.get("/api/context/events/42/assessment")
    assert response.status_code == 200
    assert response.json()["status"] == "not_applicable"
    assert response.json()["reason"] == reason
    assert state["aeriva_calls"] == []


def test_missing_partner_key_fails_gracefully(api):
    client, state = api
    client.app.state.settings = Settings("https://localloop.test", "https://aeriva.test", None)
    result = client.get("/api/context/events/42/assessment")
    assert result.json()["status"] == "unavailable"
    assert result.json()["reason"] == "aeriva_key_not_configured"
    assert not state["aeriva_calls"]


@pytest.mark.parametrize("status, expected_status, reason", [
    (401, "unavailable", "aeriva_auth_failed"),
    (429, "unavailable", "aeriva_rate_limited"),
    (422, "insufficient_data", "forecast_out_of_range"),
    (503, "unavailable", "aeriva_unavailable"),
])
def test_partner_errors_are_nonblocking(api, status, expected_status, reason):
    client, state = api
    state["aeriva_status"] = status
    result = client.get("/api/context/events/42/assessment")
    assert result.status_code == 200
    assert result.json()["status"] == expected_status
    assert result.json()["reason"] == reason
    assert result.json()["data"] is None


def test_partner_timeout_and_malformed_response_are_safe(api):
    client, state = api
    state["transport_error"] = True
    result = client.get("/api/context/events/42/assessment")
    assert result.json()["reason"] == "aeriva_unavailable"
    state["transport_error"] = False
    state["assessment"] = {"bad": "schema"}
    result = client.get("/api/context/events/42/assessment")
    assert result.json()["reason"] == "invalid_aeriva_response"


def test_unknown_event_404_without_aeriva_call(api):
    client, state = api
    state["event"] = None
    result = client.get("/api/context/events/42/assessment")
    assert result.status_code == 404
    assert result.json()["code"] == "EVENT_NOT_FOUND"
    assert not state["aeriva_calls"]


def test_integration_service_openapi_and_health(api):
    client, _ = api
    assert client.get("/api/context/health").json() == {"status": "ok"}
    assert client.get("/api/context/events/0/assessment").status_code == 422
    assert client.get("/api/context/events/42/arbitrary").status_code == 422
    spec = client.get("/openapi.json").json()
    assert "/api/context/events/{event_id}/{kind}" in spec["paths"]


@pytest.mark.parametrize("url", ["http://aeriva.stei.site", "file:///tmp", "https://user:pass@host.test", "https://host.test/path", "https://host.test?key=secret"])
def test_rejects_insecure_or_malformed_upstream_urls(url):
    with pytest.raises(ValueError):
        _safe_base_url(url)


def test_local_development_loopback_http_is_allowed():
    assert _safe_base_url("http://127.0.0.1:8765/") == "http://127.0.0.1:8765"


def test_contract_defaults_match_aeriva_v1(api):
    client, _ = api
    assert client.app.state.settings.timeout_seconds == 10.0
    assert client.app.state.settings.cache_seconds == 300


def test_bad_assessment_status_is_not_treated_as_reliable(api):
    client, state = api
    state["assessment"] = {**ASSESSMENT, "periods": [
        {**ASSESSMENT["periods"][0], "assessment_status": "assessed", "caution_level": "good"}
    ]}
    result = client.get("/api/context/events/42/assessment")
    assert result.json()["reason"] == "invalid_aeriva_response"


def test_missing_indicator_must_not_have_a_numeric_value(api):
    client, state = api
    period = ASSESSMENT["periods"][0]
    state["assessment"] = {**ASSESSMENT, "periods": [{**period, "indicators": [{
        "type": "uv_index", "value": 3, "unit": "index", "status": "unavailable",
        "source": None, "updated_at": None,
    }]}]}
    assert client.get("/api/context/events/42/assessment").json()["reason"] == "invalid_aeriva_response"


def test_recommendation_availability_requires_recommended_period(api):
    client, state = api
    state["recommendations"] = {**RECOMMENDATIONS, "status": "available"}
    assert client.get("/api/context/events/42/recommendations").json()["reason"] == "invalid_aeriva_response"


def test_aeriva_retry_once_for_transient_upstream_errors(api):
    client, state = api
    state["aeriva_status"] = 502
    # Two failed attempts, never a third attempt.
    result = client.get("/api/context/events/42/assessment").json()
    assert result["reason"] == "aeriva_unavailable"
    assert len(state["aeriva_calls"]) == 2


def test_aeriva_429_is_not_retried(api):
    client, state = api
    state["aeriva_status"] = 429
    result = client.get("/api/context/events/42/assessment").json()
    assert result["reason"] == "aeriva_rate_limited"
    assert len(state["aeriva_calls"]) == 1


def test_cache_expiration_respects_provider_headers(api):
    from localloop_context.service import _cache_ttl
    response = httpx.Response(200, headers={"Cache-Control": "max-age=180", "Age": "60"})
    assert _cache_ttl(response, 300) == 120
    assert _cache_ttl(httpx.Response(200, headers={"Cache-Control": "no-store"}), 300) == 0
    assert _cache_ttl(httpx.Response(200, headers={"Cache-Control": "max-age=0"}), 300) == 0
    assert _cache_ttl(httpx.Response(200, headers={"Expires": "Thu, 01 Jan 1970 00:00:00 GMT"}), 300) == 0
    assert _cache_ttl(httpx.Response(200, headers={"Cache-Control": "max-age=7200"}), 300) == 300


def test_transient_502_then_success_is_retried_once(api):
    client, state = api
    state["aeriva_status_once"] = 502
    result = client.get("/api/context/events/42/assessment").json()
    assert result["status"] == "insufficient_data"
    assert len(state["aeriva_calls"]) == 2


def test_rate_limited_response_exposes_retry_after_but_does_not_wait(api):
    client, state = api
    state["aeriva_status"] = 429
    state["aeriva_headers"] = {"Retry-After": "45"}
    result = client.get("/api/context/events/42/assessment").json()
    assert result["reason"] == "aeriva_rate_limited"
    assert result["retry_after_seconds"] == 45
    assert len(state["aeriva_calls"]) == 1


def test_provider_no_store_disables_caching(api):
    client, state = api
    state["aeriva_headers"] = {"Cache-Control": "no-store"}
    a = client.get("/api/context/events/42/assessment").json()
    b = client.get("/api/context/events/42/assessment").json()
    assert a["cached"] is False and b["cached"] is False
    assert len(state["aeriva_calls"]) == 2


def test_combined_outbound_timeout_is_bounded(api):
    import asyncio
    client, state = api

    async def slow_upstream(_request):
        if _request.url.path == "/api/auth/me":
            return httpx.Response(200, json={"id": "owner", "role": "organizer"})
        await asyncio.sleep(0.05)
        return httpx.Response(200, json=state["event"])

    client.app.state.upstream = httpx.AsyncClient(transport=httpx.MockTransport(slow_upstream))
    client.app.state.settings = Settings("https://localloop.test", "https://aeriva.test",
                                         "mock-key", timeout_seconds=0.005)
    result = client.get("/api/context/events/42/assessment").json()
    assert result["status"] == "unavailable"
    assert result["reason"] == "upstream_timeout"


@pytest.mark.parametrize("kind", ["assessment", "recommendations"])
def test_planning_preview_reuses_environment_contract_without_event_lookup(api, kind):
    client, state = api
    response = client.get(f"/api/context/planning/environment/{kind}", params={
        "lat": EVENT["latitude"], "lon": EVENT["longitude"],
        "start": EVENT["starts_at"], "end": EVENT["ends_at"],
    })
    assert response.status_code == 200
    assert response.json()["status"] == "insufficient_data"
    assert "event_id" not in response.json()
    assert not state["localloop_calls"]
    assert state["aeriva_calls"][0].url.path.endswith(kind)


def test_private_core_address_is_permitted_only_for_core(monkeypatch):
    monkeypatch.setenv("LOCALLOOP_API_BASE_URL", "http://core:8765")
    assert Settings.from_env().localloop_base_url == "http://core:8765"
    with pytest.raises(ValueError):
        _safe_base_url("http://core:8765")
    for url in ("http://core:8780", "http://core:8765/path", "http://core.evil.test:8765"):
        with pytest.raises(ValueError):
            _safe_base_url(url, allow_internal_core=True)
    monkeypatch.setenv("AERIVA_BASE_URL", "http://core:8765")
    with pytest.raises(ValueError):
        Settings.from_env()
