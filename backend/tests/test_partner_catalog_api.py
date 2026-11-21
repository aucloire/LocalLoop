"""Contract, authorization and privacy tests for Aeriva/CourtSlot catalog."""
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.domain.models import Event, User, Registration, AttendanceRecord
from app.infrastructure.partner_keys import (
    InvalidPartnerKey, PartnerKeysUnavailable, authenticate_partner,
)
from app.main import app

AERIVA_KEY = "aeriva-integration-test-key-2026-change-before-deploy"
COURTSLOT_KEY = "courtslot-integration-test-key-2026-change-before-deploy"


@pytest.fixture
def api(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[TestClient, sessionmaker[Session]]]:
    monkeypatch.setenv("LOCALLOOP_DATABASE_PATH", str(tmp_path / "partner.sqlite3"))
    monkeypatch.setenv("LOCALLOOP_PARTNER_AERIVA_API_KEY", AERIVA_KEY)
    monkeypatch.setenv("LOCALLOOP_PARTNER_COURTSLOT_API_KEY", COURTSLOT_KEY)
    with TestClient(app) as client:
        yield client, app.state.sessions


def headers(key: str = AERIVA_KEY) -> dict[str, str]:
    return {"X-API-Key": key}


def events(sessions: sessionmaker[Session]) -> tuple[int, int, int]:
    now = datetime.now(UTC).replace(tzinfo=None)
    with sessions.begin() as session:
        models = [
            Event(
                title="Bandung Outdoor Sports", description="Community tennis event",
                category="Sports", event_format="in_person", location="Bandung City",
                starts_at=now + timedelta(days=7),
                ends_at=now + timedelta(days=7, hours=3),
                registration_opens_at=now, registration_closes_at=now + timedelta(days=6),
                capacity=40, waitlist_enabled=True, status="published",
            ),
            Event(title="Private Draft", capacity=1, status="draft"),
            Event(title="Cancelled Event", capacity=1, status="cancelled"),
        ]
        session.add_all(models)
        session.flush()
        return tuple(item.id for item in models)


@pytest.mark.parametrize("key", [AERIVA_KEY, COURTSLOT_KEY])
def test_each_partner_key_reads_published_catalog(api, key: str) -> None:
    client, sessions = api
    event_id, _, _ = events(sessions)
    response = client.get("/api/public/events", headers=headers(key))
    assert response.status_code == 200, response.text
    assert response.json() == {
        "items": [{
            "id": event_id, "title": "Bandung Outdoor Sports", "capacity": 40,
            "waitlist_enabled": True, "status": "published", "category": "Sports",
            "description": "Community tennis event", "event_format": "in_person",
            "location": "Bandung City",
            "starts_at": response.json()["items"][0]["starts_at"],
            "ends_at": response.json()["items"][0]["ends_at"],
            "registration_opens_at": response.json()["items"][0]["registration_opens_at"],
            "registration_closes_at": response.json()["items"][0]["registration_closes_at"],
        }]
    }
    assert response.json()["items"][0]["starts_at"].endswith("Z")
    detail = client.get(f"/api/public/events/{event_id}", headers=headers(key))
    assert detail.status_code == 200
    assert detail.json() == response.json()["items"][0]


def test_partner_catalog_reuses_filtered_public_catalog(api) -> None:
    client, sessions = api
    event_id, _, _ = events(sessions)
    params = {"q": "TENNIS", "category": "sports", "event_format": "in_person", "location": "bandung"}
    partner = client.get("/api/public/events", params=params, headers=headers())
    public = client.get("/api/events", params=params)
    assert partner.status_code == 200
    assert partner.json() == public.json()
    assert partner.json()["items"][0]["id"] == event_id
    assert client.get("/api/public/events", params={"category": "culture"}, headers=headers()).json() == {"items": []}


def test_partner_date_filters_and_validation(api) -> None:
    client, sessions = api
    event_id, _, _ = events(sessions)
    start = client.get(f"/api/events/{event_id}").json()["starts_at"]
    assert len(client.get("/api/public/events", params={"starts_from": start}, headers=headers()).json()["items"]) == 1
    assert client.get("/api/public/events", params={"starts_before": start}, headers=headers()).json() == {"items": []}
    assert client.get("/api/public/events", params={"starts_from": "2026-12-01T11:00:00"}, headers=headers()).status_code == 422
    assert client.get("/api/public/events", params={"event_format": "hybrid"}, headers=headers()).status_code == 422
    assert client.get("/api/public/events/0", headers=headers()).status_code == 422


def test_unpublished_event_cannot_be_discovered(api) -> None:
    client, sessions = api
    public, draft, cancelled = events(sessions)
    assert client.get(f"/api/public/events/{public}", headers=headers()).status_code == 200
    for hidden_id in (draft, cancelled, 99999):
        result = client.get(f"/api/public/events/{hidden_id}", headers=headers())
        assert result.status_code == 404
        assert result.json() == {"code": "EVENT_NOT_FOUND", "message": "Event not found"}
    assert len(client.get("/api/public/events", headers=headers()).json()["items"]) == 1


@pytest.mark.parametrize("path", ["/api/public/events", "/api/public/events/1"])
def test_partner_endpoints_reject_missing_wrong_and_misplaced_keys(api, path: str) -> None:
    client, _ = api
    for kwargs in (
        {}, {"headers": headers("wrong-key")},
        {"params": {"X-API-Key": AERIVA_KEY}},
        {"headers": {"Authorization": f"Bearer {AERIVA_KEY}"}},
    ):
        response = client.get(path, **kwargs)
        assert response.status_code == 401, response.text
        assert response.json() == {
            "code": "INVALID_API_KEY", "message": "Valid X-API-Key header is required",
        }
        assert "Bearer" not in response.headers.get("WWW-Authenticate", "")
        assert response.headers["cache-control"] == "no-store"


@pytest.mark.parametrize("path", ["/api/public/events", "/api/public/events/1"])
def test_missing_config_fails_closed(api, monkeypatch: pytest.MonkeyPatch, path: str) -> None:
    client, _ = api
    monkeypatch.delenv("LOCALLOOP_PARTNER_AERIVA_API_KEY")
    monkeypatch.delenv("LOCALLOOP_PARTNER_COURTSLOT_API_KEY")
    response = client.get(path, headers=headers())
    assert response.status_code == 503
    assert response.json() == {"code": "PARTNER_AUTH_UNAVAILABLE", "message": "Partner access is not configured"}
    assert client.get("/api/health").status_code == 200
    assert client.get("/api/events").status_code == 200


@pytest.mark.parametrize("bad", ["short", "", "🌈" * 40])
def test_weak_or_unicode_secret_is_configuration_error(api, monkeypatch: pytest.MonkeyPatch, bad: str) -> None:
    monkeypatch.setenv("LOCALLOOP_PARTNER_AERIVA_API_KEY", bad)
    response = api[0].get("/api/public/events", headers=headers(COURTSLOT_KEY))
    assert response.status_code == 503


def test_duplicate_team_keys_fail_closed(api, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LOCALLOOP_PARTNER_COURTSLOT_API_KEY", AERIVA_KEY)
    assert api[0].get("/api/public/events", headers=headers(AERIVA_KEY)).status_code == 503


def test_configuring_only_one_partner_is_allowed(api, monkeypatch: pytest.MonkeyPatch) -> None:
    client, _ = api
    monkeypatch.delenv("LOCALLOOP_PARTNER_COURTSLOT_API_KEY")
    assert client.get("/api/public/events", headers=headers()).status_code == 200
    assert client.get("/api/public/events", headers=headers(COURTSLOT_KEY)).status_code == 401


def test_rotating_one_key_revokes_old_key_without_affecting_other_partner(api, monkeypatch: pytest.MonkeyPatch) -> None:
    client, _ = api
    rotated = "replacement-aeriva-only-key-at-least-thirty-two-bytes"
    monkeypatch.setenv("LOCALLOOP_PARTNER_AERIVA_API_KEY", rotated)
    assert client.get("/api/public/events", headers=headers(AERIVA_KEY)).status_code == 401
    assert client.get("/api/public/events", headers=headers(rotated)).status_code == 200
    assert client.get("/api/public/events", headers=headers(COURTSLOT_KEY)).status_code == 200


def test_no_individual_data_or_sensitive_model_columns_in_partner_responses(api) -> None:
    client, sessions = api
    event_id, _, _ = events(sessions)
    with sessions.begin() as session:
        account = User(id="some-participant", email="private@example.com", password_hash="hash", role="participant")
        session.add(account)
        session.flush()
        registration = Registration(event_id=event_id, participant_id=account.id, status="confirmed")
        session.add(registration)
        session.flush()
        session.add(AttendanceRecord(
            event_id=event_id, registration_id=registration.id,
            participant_id=account.id, checked_in_by="organizer-id",
            checked_in_at=datetime.now(UTC).replace(tzinfo=None),
        ))
    for url in ("/api/public/events", f"/api/public/events/{event_id}"):
        body = client.get(url, headers=headers()).text.lower()
        for sensitive in ("private@example.com", "some-participant", "password", "organizer_id", "checked_in_by", "attendance", "registrations"):
            assert sensitive not in body


def test_partner_key_validator_handles_missing_and_unicode_untrusted_inputs(api) -> None:
    assert authenticate_partner(AERIVA_KEY) == "aeriva"
    assert authenticate_partner(COURTSLOT_KEY) == "courtslot"
    for supplied in (None, "", "non-ascii-🌈"):
        with pytest.raises(InvalidPartnerKey):
            authenticate_partner(supplied)


def test_partner_schema_uses_api_key_not_bearer(api) -> None:
    client, _ = api
    schema = client.get("/openapi.json").json()
    paths = schema["paths"]
    for endpoint, operation_id in (
        ("/api/public/events", "list_partner_events"),
        ("/api/public/events/{event_id}", "get_partner_event"),
    ):
        operation = paths[endpoint]["get"]
        assert operation["operationId"] == operation_id
        assert operation["security"] == [{"partnerApiKey": []}]
        assert {"200", "401", "503"} <= set(operation["responses"])
    assert schema["components"]["securitySchemes"]["partnerApiKey"] == {
        "type": "apiKey", "in": "header", "name": "X-API-Key",
    }
    for name in ("/api/events", "/api/events/{event_id}"):
        assert "security" not in paths[name]["get"]
