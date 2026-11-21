"""In-app message privacy, idempotency and lifecycle coverage."""
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.domain.models import Event, Notification, User
from app.infrastructure.auth import Principal, UserRole, issue_access_token
from app.main import app

SECRET = "notification-test-jwt-secret-longer-than-thirty-two-bytes"


@pytest.fixture
def api(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[TestClient, sessionmaker[Session]]]:
    monkeypatch.setenv("LOCALLOOP_DATABASE_PATH", str(tmp_path / "notifications.sqlite3"))
    monkeypatch.setenv("LOCALLOOP_JWT_SECRET", SECRET)
    with TestClient(app) as client:
        yield client, app.state.sessions


def account(sessions: sessionmaker[Session], user_id: str, *, role: str = "participant") -> dict[str, str]:
    with sessions.begin() as session:
        session.add(User(id=user_id, email=f"{user_id}@example.com", role=role,
                         password_hash="not-a-real-password-hash"))
    enum = UserRole.ORGANIZER if role == "organizer" else UserRole.PARTICIPANT
    return {"Authorization": "Bearer " + issue_access_token(Principal(user_id, enum))}


def new_event(sessions: sessionmaker[Session], *, status: str = "published", capacity: int = 1) -> int:
    with sessions.begin() as session:
        event = Event(title="Community Meetup", organizer_id="owner", capacity=capacity,
                      waitlist_enabled=True, status=status,
                      starts_at=datetime.now(UTC).replace(tzinfo=None) + timedelta(days=5),
                      ends_at=datetime.now(UTC).replace(tzinfo=None) + timedelta(days=5, hours=2))
        session.add(event)
        session.flush()
        return event.id


def inbox(client: TestClient, headers: dict[str, str], **params: object) -> dict:
    response = client.get("/api/notifications/me", headers=headers, params=params)
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "private, no-store"
    return response.json()


def test_registration_and_waitlist_offer_generate_private_messages(api) -> None:
    client, sessions = api
    account(sessions, "owner", role="organizer")
    alice = account(sessions, "alice")
    bob = account(sessions, "bob")
    event_id = new_event(sessions)
    url = f"/api/events/{event_id}/registrations"
    assert client.post(url, headers=alice, json={}).status_code == 201
    assert client.post(url, headers=bob, json={"join_waitlist": True}).status_code == 201
    assert inbox(client, alice)["items"][0]["kind"] == "registration_confirmed"
    assert inbox(client, bob)["items"][0]["kind"] == "registration_waitlisted"
    assert client.delete(url + "/me", headers=alice).status_code == 204
    items = inbox(client, bob)["items"]
    assert [item["kind"] for item in items] == ["seat_offer", "registration_waitlisted"]
    assert items[0]["offer_id"] is not None
    offer_id = items[0]["offer_id"]
    assert client.post(f"/api/waitlist-offers/{offer_id}/accept", headers=bob).status_code == 200
    assert inbox(client, bob)["items"][0]["kind"] == "offer_accepted"
    assert inbox(client, alice)["unread_count"] == 1
    assert "bob" not in client.get("/api/notifications/me", headers=alice).text
    with sessions() as session:
        assert len(session.scalars(select(Notification)).all()) == 4


def test_unread_filter_and_mark_read_are_user_scoped_and_idempotent(api) -> None:
    client, sessions = api
    owner = account(sessions, "owner", role="organizer")
    alice = account(sessions, "alice")
    bob = account(sessions, "bob")
    event_id = new_event(sessions)
    assert client.post(f"/api/events/{event_id}/registrations", headers=alice, json={}).status_code == 201
    ident = inbox(client, alice)["items"][0]["id"]
    url = f"/api/notifications/me/{ident}/read"
    assert client.patch(url, headers=bob).status_code == 404
    assert client.patch(url, headers=owner).status_code == 404
    first = client.patch(url, headers=alice)
    assert first.status_code == 200
    assert first.json()["read_at"].endswith("Z")
    assert first.headers["cache-control"] == "private, no-store"
    assert client.patch(url, headers=alice).json()["read_at"] == first.json()["read_at"]
    assert inbox(client, alice, unread_only=True) == {"items": [], "unread_count": 0}
    assert len(inbox(client, alice)["items"]) == 1
    assert client.patch("/api/notifications/me/999999/read", headers=alice).status_code == 404
    assert client.get("/api/notifications/me").status_code == 401
    assert client.patch(url).status_code == 401
    assert client.get("/api/notifications/me", headers=alice, params={"limit": 0}).status_code == 422
    assert client.get("/api/notifications/me", headers=alice, params={"limit": 101}).status_code == 422


def test_event_cancellation_notifies_active_users_exactly_once(api) -> None:
    client, sessions = api
    owner = account(sessions, "owner", role="organizer")
    alice = account(sessions, "alice")
    bob = account(sessions, "bob")
    event_id = new_event(sessions, capacity=2)
    for auth in (alice, bob):
        assert client.post(f"/api/events/{event_id}/registrations", headers=auth, json={}).status_code == 201
    url = f"/api/events/{event_id}/cancel"
    assert client.post(url, headers=owner, json={"reason": "Venue unavailable"}).status_code == 200
    assert client.post(url, headers=owner, json={"reason": "Venue unavailable"}).status_code == 200
    for auth in (alice, bob):
        assert [n["kind"] for n in inbox(client, auth)["items"]] == ["event_cancelled", "registration_confirmed"]
    assert inbox(client, owner)["items"] == []
    with sessions() as session:
        assert len(session.scalars(select(Notification).where(Notification.kind == "event_cancelled")).all()) == 2


def test_organizer_reminders_respect_ownership_reconfirmation_and_dedupe(api) -> None:
    client, sessions = api
    owner = account(sessions, "owner", role="organizer")
    other = account(sessions, "other", role="organizer")
    alice = account(sessions, "alice")
    bob = account(sessions, "bob")
    event_id = new_event(sessions, capacity=2)
    for auth in (alice, bob):
        assert client.post(f"/api/events/{event_id}/registrations", headers=auth, json={}).status_code == 201
    assert client.patch(f"/api/events/{event_id}/reconfirmation/me", headers=bob,
                        json={"intent": "attending"}).status_code == 200
    url = f"/api/events/{event_id}/reconfirmation-reminders"
    assert client.post(url, headers=other).status_code == 403
    assert client.post(url, headers=alice).status_code == 403
    assert client.post(url).status_code == 401
    first = client.post(url, headers=owner)
    assert first.status_code == 200
    assert first.json() == {"eligible": 1, "created": 1}
    assert client.post(url, headers=owner).json() == {"eligible": 1, "created": 0}
    assert [n["kind"] for n in inbox(client, alice)["items"]] == ["reconfirmation_reminder", "registration_confirmed"]
    assert [n["kind"] for n in inbox(client, bob)["items"]] == ["registration_confirmed"]
    assert client.patch(f"/api/events/{event_id}/reconfirmation/me", headers=alice,
                        json={"intent": "unsure"}).status_code == 200
    assert client.post(url, headers=owner).json() == {"eligible": 0, "created": 0}


def test_checkin_generates_notification_and_does_not_duplicate(api) -> None:
    client, sessions = api
    owner = account(sessions, "owner", role="organizer")
    alice = account(sessions, "alice")
    event_id = new_event(sessions)
    assert client.post(f"/api/events/{event_id}/registrations", headers=alice, json={}).status_code == 201
    url = f"/api/events/{event_id}/checkins"
    assert client.post(url, headers=owner, json={"participant_id": "alice"}).status_code == 200
    assert client.post(url, headers=owner, json={"participant_id": "alice"}).status_code == 200
    assert [n["kind"] for n in inbox(client, alice)["items"]] == ["checked_in", "registration_confirmed"]


def test_notifications_read_requires_real_account_even_with_valid_signature(api) -> None:
    client, sessions = api
    missing = {"Authorization": "Bearer " + issue_access_token(Principal("missing", UserRole.PARTICIPANT))}
    assert client.get("/api/notifications/me", headers=missing).status_code == 401
    owner = account(sessions, "owner", role="organizer")
    # Both roles can read their own inbox.
    assert inbox(client, owner) == {"items": [], "unread_count": 0}


def test_reconfirmation_reminders_for_unpublished_event_rejected(api) -> None:
    client, sessions = api
    owner = account(sessions, "owner", role="organizer")
    event_id = new_event(sessions, status="draft")
    assert client.post(f"/api/events/{event_id}/reconfirmation-reminders", headers=owner).status_code == 409
    assert client.post("/api/events/999999/reconfirmation-reminders", headers=owner).status_code == 404


def test_explicit_v5_to_v6_migration_preserves_user_events_and_offers(tmp_path: Path) -> None:
    from app.infrastructure.database import create_sqlite_engine
    from app.infrastructure.migrations import (
        CURRENT_SCHEMA_VERSION, MigrationRequired,
        check_database_ready, migrate_database,
    )

    engine = create_sqlite_engine(tmp_path / "upgrade.sqlite3")
    try:
        assert migrate_database(engine) is True
        with engine.begin() as conn:
            conn.exec_driver_sql("INSERT INTO events (id,title,capacity,status,waitlist_enabled) "
                                  "VALUES (42,'Preserved event',8,'published',0)")
            conn.exec_driver_sql("INSERT INTO users (id,email,password_hash,role) "
                                  "VALUES ('alice','alice@example.com','hash','participant')")
            conn.exec_driver_sql("DROP TABLE notifications")
            conn.exec_driver_sql("DELETE FROM schema_migrations WHERE version>=6")
        with pytest.raises(MigrationRequired):
            check_database_ready(engine)
        assert migrate_database(engine) is True
        check_database_ready(engine)
        assert migrate_database(engine) is False
        with engine.connect() as conn:
            assert conn.exec_driver_sql("SELECT title FROM events WHERE id=42").scalar_one() == "Preserved event"
            assert conn.exec_driver_sql("SELECT email FROM users WHERE id='alice'").scalar_one() == "alice@example.com"
            assert conn.exec_driver_sql("SELECT version FROM schema_migrations ORDER BY version").fetchall() == [
                (v,) for v in range(1, CURRENT_SCHEMA_VERSION + 1)
            ]
    finally:
        engine.dispose()
