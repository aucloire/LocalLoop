from dataclasses import replace

import httpx
import pytest
from fastapi.testclient import TestClient

from localloop_context.main import app

PATH = "/api/context/planning/geocode"
TOKEN = {"Authorization": "Bearer organizer-token"}
PLACE = {"formatted": "Jalan Ganesha, Bandung, Indonesia", "lat": -6.89, "lon": 107.61,
         "country_code": "id", "result_type": "street", "rank": {"confidence": 0.95},
         "datasource": {"sourcename": "openstreetmap"}}


@pytest.fixture
def api(monkeypatch):
    monkeypatch.setenv("LOCALLOOP_API_BASE_URL", "https://core.test")
    monkeypatch.setenv("LOCALLOOP_GEOAPIFY_API_KEY", "private-geocoding-key")
    state = {"calls": [], "role": "organizer", "status": 200, "results": [PLACE]}

    def respond(request):
        if request.url.host == "core.test":
            assert request.headers["Authorization"] == TOKEN["Authorization"]
            return httpx.Response(200, json={"id": "owner", "role": state["role"]})
        state["calls"].append(request)
        assert request.url.host == "api.geoapify.com"
        assert "Authorization" not in request.headers
        assert "X-API-Key" not in request.headers
        return httpx.Response(state["status"], json={"results": state["results"]})

    with TestClient(app) as client:
        client.app.state.upstream = httpx.AsyncClient(transport=httpx.MockTransport(respond))
        yield client, state


def search(client, query="Jalan Ganesha, Bandung", headers=TOKEN):
    return client.post(PATH, headers=headers, json={"query": query})


def test_geocoding_returns_candidates_without_credentials(api):
    client, state = api
    result = search(client)
    assert result.status_code == 200
    assert result.json()["data"]["items"] == [{"label": PLACE["formatted"], "lat": -6.89,
        "lon": 107.61, "result_type": "street", "confidence": 0.95}]
    assert len(result.json()["data"]["attribution"]) == 2
    assert result.headers["cache-control"] == "no-store"
    assert "private-geocoding-key" not in result.text
    req = state["calls"][0]
    assert req.url.params["apiKey"] == "private-geocoding-key"
    assert req.url.params["filter"] == "countrycode:id"
    assert req.url.params["text"] == "Jalan Ganesha, Bandung"


def test_requires_organizer_and_valid_query(api):
    client, state = api
    assert search(client, headers={}).status_code == 401
    state["role"] = "participant"
    assert search(client).status_code == 403
    state["role"] = "organizer"
    assert search(client, "   ").status_code == 422
    assert not state["calls"]


def test_no_match_does_not_invent_coordinates(api):
    client, state = api
    state["results"] = [{**PLACE, "result_type": "city"}, {**PLACE, "country_code": "sg"},
                        {**PLACE, "datasource": {"sourcename": "other"}}]
    assert search(client).json()["data"]["items"] == []
    state["results"] = []
    assert search(client).json()["status"] == "available"


@pytest.mark.parametrize("status,reason", [(403, "geocoding_auth_failed"), (429, "geocoding_rate_limited"),
                                           (503, "geocoding_unavailable")])
def test_provider_error_is_nonblocking_and_not_retried(api, status, reason):
    client, state = api
    state["status"] = status
    assert search(client).json()["reason"] == reason
    assert len(state["calls"]) == 1


def test_missing_key_and_malformed_result(api):
    client, state = api
    settings = client.app.state.settings
    client.app.state.settings = replace(settings, geoapify_api_key=None)
    assert search(client).json()["reason"] == "geocoding_key_not_configured"
    assert not state["calls"]
    client.app.state.settings = settings
    state["results"] = [{**PLACE, "lat": 999}]
    assert search(client).json()["reason"] == "invalid_geocoding_response"


def test_geocoding_quota(monkeypatch, api):
    client, state = api
    monkeypatch.setattr("localloop_context.service.monotonic", lambda: 100.0)
    for _ in range(4):
        assert search(client).json()["status"] == "available"
    assert search(client).json()["reason"] == "geocoding_rate_limited"
    assert len(state["calls"]) == 4


def test_daily_quota_expires(monkeypatch):
    from collections import deque
    from localloop_context.service import IntegrationCache

    cache = IntegrationCache()
    cache._attempts["geoapify"] = deque([100.0] * 2000)
    monkeypatch.setattr("localloop_context.service.monotonic", lambda: 200.0)
    assert not cache.reserve_geocoding()
    monkeypatch.setattr("localloop_context.service.monotonic", lambda: 86501.0)
    assert cache.reserve_geocoding()
