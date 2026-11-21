"""HTTP regression tests for event planning, search and lifecycle extensions."""
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.domain.models import Event, Registration, WaitlistOffer
from app.main import app

PASSWORD = "secure-example-passphrase-1234"
SECRET = "batch-a-test-secret-with-at-least-32-bytes"


@pytest.fixture
def api(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[TestClient, sessionmaker[Session]]]:
    monkeypatch.setenv("LOCALLOOP_DATABASE_PATH", str(tmp_path / "event-domain.sqlite3"))
    monkeypatch.setenv("LOCALLOOP_JWT_SECRET", SECRET)
    with TestClient(app) as client:
        yield client, app.state.sessions


def signup(client: TestClient, email: str, role: str) -> tuple[str, dict[str, str]]:
    created = client.post("/api/auth/register", json={
        "email": email, "password": PASSWORD, "role": role,
    })
    assert created.status_code == 201, created.text
    login = client.post("/api/auth/login", json={"email": email, "password": PASSWORD})
    assert login.status_code == 200
    return created.json()["id"], {"Authorization": f"Bearer {login.json()['access_token']}"}


def draft_payload(**changes: object) -> dict:
    today = datetime.now(UTC)
    start = today + timedelta(days=10)
    body = {
        "title": "Tennis Workshop", "capacity": 1,
        "waitlist_enabled": True,
        "event_format": "in_person",
        "starts_at": start.isoformat(),
        "ends_at": (start + timedelta(hours=3)).isoformat(),
        "registration_opens_at": (today - timedelta(hours=1)).isoformat(),
        "registration_closes_at": (start - timedelta(hours=1)).isoformat(),
        "location": "Bandung Central", "category": "Sports",
        "description": "Learn tennis fundamentals in a friendly workshop",
    }
    body.update(changes)
    return body


def new_event(client: TestClient, auth: dict[str, str], **overrides: object) -> int:
    response = client.post("/api/events", headers=auth, json=draft_payload(**overrides))
    assert response.status_code == 201, response.text
    return response.json()["id"]


def publish(client: TestClient, id_: int, auth: dict[str, str]):
    return client.post(f"/api/events/{id_}/publish", headers=auth)


def test_signup_role_is_enforced_in_http_event_workflow(api):
    client, _ = api
    _, participant = signup(client, "participant-a@example.com", "participant")
    organizer_id, organizer = signup(client, "organizer-a@example.com", "organizer")
    assert client.post("/api/events", json=draft_payload(), headers=participant).status_code == 403
    event_id = new_event(client, organizer)
    assert publish(client, event_id, organizer).status_code == 200
    assert client.get("/api/auth/me", headers=organizer).json() == {
        "id": organizer_id, "role": "organizer"
    }
    assert client.post(f"/api/events/{event_id}/registrations", json={}, headers=organizer).status_code == 403
    assert client.post(f"/api/events/{event_id}/registrations", json={}, headers=participant).status_code == 201


def test_public_catalog_shows_rich_event_fields_and_filters(api):
    client, _ = api
    _, owner = signup(client, "owner@example.com", "organizer")
    first = new_event(client, owner)
    second = new_event(client, owner, title="Online Workshop", event_format="online", location=None,
        category="Education", description="Remote classroom")
    hidden = new_event(client, owner, title="Hidden Draft")
    assert publish(client, first, owner).status_code == 200
    assert publish(client, second, owner).status_code == 200
    catalog = client.get("/api/events").json()["items"]
    assert [e["id"] for e in catalog] == [first, second]
    details = client.get(f"/api/events/{first}").json()
    assert details["description"].startswith("Learn tennis")
    assert details["category"] == "Sports"
    assert details["location"] == "Bandung Central"
    assert details["starts_at"].endswith("Z")
    assert client.get("/api/events", params={"q": "TENNIS"}).json()["items"][0]["id"] == first
    assert client.get("/api/events", params={"q": "classroom"}).json()["items"][0]["id"] == second
    assert client.get("/api/events", params={"category": "sports"}).json()["items"][0]["id"] == first
    assert client.get("/api/events", params={"event_format": "online"}).json()["items"][0]["id"] == second
    assert client.get("/api/events", params={"location": "BANDUNG"}).json()["items"][0]["id"] == first
    assert client.get("/api/events", params={"location": "Jakarta"}).json()["items"] == []
    assert client.get("/api/events", params={"q": "hidden draft"}).json()["items"] == []
    assert client.get(f"/api/events/{hidden}").status_code == 404


def test_catalog_search_escaping_and_date_bounds(api):
    client, _ = api
    _, owner = signup(client, "owner@example.com", "organizer")
    id_ = new_event(client, owner, title="100% Local Workshop")
    publish(client, id_, owner)
    assert client.get("/api/events", params={"q": "%"}).json()["items"][0]["id"] == id_
    assert client.get("/api/events", params={"q": "_"}).json()["items"] == []
    starts = client.get(f"/api/events/{id_}").json()["starts_at"]
    assert client.get("/api/events", params={"starts_from": starts}).json()["items"][0]["id"] == id_
    assert client.get("/api/events", params={"starts_before": starts}).json()["items"] == []
    assert client.get("/api/events", params={"starts_from": "2026-12-01T12:00:00"}).status_code == 422


def test_draft_can_be_partially_edited_by_owner_only(api):
    client, sessions = api
    _, owner = signup(client, "owner@example.com", "organizer")
    _, other = signup(client, "other@example.com", "organizer")
    _, participant = signup(client, "participant@example.com", "participant")
    id_ = new_event(client, owner)
    url = f"/api/events/{id_}"
    assert client.patch(url, json={"title": "New title"}).status_code == 401
    assert client.patch(url, json={"title": "New title"}, headers=participant).status_code == 403
    assert client.patch(url, json={"title": "New title"}, headers=other).status_code == 403
    assert client.patch(url, json={"title": "  New title  ", "description": None}, headers=owner).status_code == 200
    with sessions() as session:
        changed = session.get(Event, id_)
        assert changed.title == "New title"
        assert changed.description is None
        assert changed.capacity == 1
    assert publish(client, id_, owner).status_code == 200
    assert client.patch(url, json={"title": "Not allowed"}, headers=owner).status_code == 409


@pytest.mark.parametrize("payload", [
    {"capacity": None}, {"title": None}, {"waitlist_enabled": None},
    {"title": " "}, {"description": "x" * 2001},
    {"starts_at": "2026-11-29T12:00:00"}, {"organizer_id": "somebody-else"},
])
def test_edit_rejects_invalid_fields(api, payload):
    client, _ = api
    _, owner = signup(client, "owner@example.com", "organizer")
    id_ = new_event(client, owner)
    assert client.patch(f"/api/events/{id_}", json=payload, headers=owner).status_code in (409, 422)


def test_registration_window_enforced_without_releasing_seats(api):
    client, sessions = api
    _, owner = signup(client, "owner@example.com", "organizer")
    _, participant = signup(client, "participant@example.com", "participant")
    today = datetime.now(UTC)
    id_ = new_event(client, owner, registration_opens_at=(today + timedelta(days=2)).isoformat(),
        registration_closes_at=(today + timedelta(days=3)).isoformat())
    publish(client, id_, owner)
    response = client.post(f"/api/events/{id_}/registrations", headers=participant, json={})
    assert response.status_code == 409
    assert response.json()["code"] == "REGISTRATION_CLOSED"
    with sessions() as session:
        assert session.scalars(select(Registration)).all() == []


def test_event_cancellation_is_atomic_and_idempotent(api):
    client, sessions = api
    _, owner = signup(client, "owner@example.com", "organizer")
    _, guest = signup(client, "guest@example.com", "participant")
    _, waiting = signup(client, "waiting@example.com", "participant")
    id_ = new_event(client, owner)
    publish(client, id_, owner)
    assert client.post(f"/api/events/{id_}/registrations", headers=guest, json={}).status_code == 201
    assert client.post(f"/api/events/{id_}/registrations", headers=waiting, json={"join_waitlist":True}).status_code == 201
    url = f"/api/events/{id_}/cancel"
    response = client.post(url, headers=owner, json={"reason": "Bad weather"})
    assert response.status_code == 200
    assert response.json() == {"status": "cancelled", "changed": True}
    assert client.post(url, headers=owner, json={"reason": "Retry"}).json() == {"status": "cancelled", "changed": False}
    assert client.get(f"/api/events/{id_}").status_code == 404
    with sessions() as session:
        e = session.get(Event, id_)
        assert e.cancellation_reason == "Bad weather"
        assert [r.status for r in session.scalars(select(Registration))] == ["cancelled", "cancelled"]
        assert session.scalars(select(WaitlistOffer)).all() == []
    assert client.post(f"/api/events/{id_}/registrations", headers=guest, json={}).status_code == 409
    assert publish(client, id_, owner).status_code == 409


def test_cancellation_requires_owner_and_reason(api):
    client, _ = api
    _, owner = signup(client, "owner@example.com", "organizer")
    _, other = signup(client, "other@example.com", "organizer")
    id_ = new_event(client, owner)
    url=f"/api/events/{id_}/cancel"
    assert client.post(url, json={"reason": "No"}).status_code == 401
    assert client.post(url, headers=other, json={"reason": "No"}).status_code == 403
    assert client.post(url, headers=owner, json={"reason": " "}).status_code == 422
    assert client.post(url, headers=owner, json={"reason": "Cancelled"}).status_code == 200


@pytest.mark.parametrize("changes", [
    {"registration_opens_at": (datetime.now(UTC) + timedelta(days=20)).isoformat(),
     "registration_closes_at": None},
    {"registration_opens_at": (datetime.now(UTC) + timedelta(days=3)).isoformat(),
     "registration_closes_at": (datetime.now(UTC) + timedelta(days=2)).isoformat()},
])
def test_invalid_registration_window_blocks_publication(api, changes):
    client, _ = api
    _, owner = signup(client, "owner@example.com", "organizer")
    id_ = new_event(client, owner, **changes)
    response = publish(client, id_, owner)
    assert response.status_code == 409
    assert response.json()["code"] == "EVENT_NOT_PUBLISHABLE"
