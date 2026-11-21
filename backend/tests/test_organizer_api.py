from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.application.accounts import (
    AccountAlreadyExists,
    authenticate_account,
    provision_organizer,
)
from app.domain.models import AttendanceRecord, Event, Registration, User
from app.infrastructure.auth import Principal, UserRole, issue_access_token
from app.main import app

SECRET = "testing-local-loop-organizer-api-long-secret-string"
PASSWORD = "organizer-password-very-long"
START = datetime(2026, 12, 1, 9, tzinfo=UTC)


@pytest.fixture
def api(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[TestClient, sessionmaker[Session]]]:
    monkeypatch.setenv("LOCALLOOP_DATABASE_PATH", str(tmp_path / "organizer.sqlite3"))
    monkeypatch.setenv("LOCALLOOP_JWT_SECRET", SECRET)
    with TestClient(app) as client:
        yield client, app.state.sessions


def organizer(sessions: sessionmaker[Session], email: str = "host@example.com") -> tuple[str, dict[str, str]]:
    user = provision_organizer(sessions, email, PASSWORD)
    token = issue_access_token(authenticate_account(sessions, email, PASSWORD))
    return user.id, {"Authorization": f"Bearer {token}"}


def participant(client: TestClient, email: str = "guest@example.com") -> tuple[str, dict[str, str]]:
    result = client.post("/api/auth/register", json={"email": email, "password": PASSWORD})
    assert result.status_code == 201
    token = client.post("/api/auth/login", json={"email": email, "password": PASSWORD})
    assert token.status_code == 200
    return result.json()["id"], {"Authorization": f"Bearer {token.json()['access_token']}"}


def draft_body(**overrides: object) -> dict:
    body = {
        "title": "Community Workshop",
        "capacity": 2,
        "waitlist_enabled": True,
        "event_format": "in_person",
        "starts_at": START.isoformat(),
        "ends_at": (START + timedelta(hours=2)).isoformat(),
        "location": "Community Hall",
    }
    body.update(overrides)
    return body


def create(client: TestClient, auth: dict[str, str], body: dict | None = None):
    return client.post("/api/events", headers=auth, json=draft_body() if body is None else body)


def publish(client: TestClient, event_id: int, auth: dict[str, str]):
    return client.post(f"/api/events/{event_id}/publish", headers=auth)


def test_trusted_provisioning_creates_organizer_with_hashed_password(api: tuple[TestClient, sessionmaker[Session]]) -> None:
    client, sessions = api
    organizer_id, auth = organizer(sessions)
    with sessions() as session:
        account = session.get(User, organizer_id)
        assert account.role == "organizer"
        assert account.email == "host@example.com"
        assert account.password_hash.startswith("$argon2id$")
        assert PASSWORD not in account.password_hash
    identity = client.get("/api/auth/me", headers=auth)
    assert identity.json() == {"id": organizer_id, "role": "organizer"}


def test_provision_does_not_promote_participant_or_duplicate_organizer(api: tuple[TestClient, sessionmaker[Session]]) -> None:
    client, sessions = api
    participant(client, "existing@example.com")
    with pytest.raises(AccountAlreadyExists):
        provision_organizer(sessions, "EXISTING@example.com", PASSWORD)
    organizer(sessions)
    with pytest.raises(AccountAlreadyExists):
        provision_organizer(sessions, "HOST@example.COM", PASSWORD)
    with sessions() as session:
        assert len(session.scalars(select(User)).all()) == 2


def test_provision_rejects_invalid_password(api: tuple[TestClient, sessionmaker[Session]]) -> None:
    _, sessions = api
    with pytest.raises(ValueError):
        provision_organizer(sessions, "host@example.com", "short")


def test_cli_provisions_account_without_password_argument(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    from app.cli import provision_organizer as cli

    database_path = tmp_path / "organizer.sqlite3"
    monkeypatch.setattr("sys.argv", ["provision_organizer", "--database", str(database_path), "--email", "Org@Example.com"])
    responses = iter([PASSWORD, PASSWORD])
    monkeypatch.setattr(cli, "getpass", lambda _: next(responses))
    assert cli.main() == 0
    assert PASSWORD not in capsys.readouterr().out
    assert database_path.exists()
    from app.infrastructure.database import create_session_factory, create_sqlite_engine
    engine = create_sqlite_engine(database_path)
    try:
        with create_session_factory(engine)() as session:
            users = session.scalars(select(User)).all()
            assert len(users) == 1
            assert users[0].email == "org@example.com"
            assert users[0].role == "organizer"
    finally:
        engine.dispose()


def test_cli_refuses_mismatched_passwords(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from app.cli import provision_organizer as cli
    database_path = tmp_path / "organizer.sqlite3"
    monkeypatch.setattr("sys.argv", ["provision_organizer", "--database", str(database_path), "--email", "host@example.com"])
    responses = iter([PASSWORD, "another-password"])
    monkeypatch.setattr(cli, "getpass", lambda _: next(responses))
    with pytest.raises(SystemExit) as exc:
        cli.main()
    assert exc.value.code != 0
    assert not database_path.exists()


def test_owner_creates_hidden_draft_then_publishes_into_catalog(api: tuple[TestClient, sessionmaker[Session]]) -> None:
    client, sessions = api
    owner_id, auth = organizer(sessions)
    response = create(client, auth)
    assert response.status_code == 201
    event_id = response.json()["id"]
    assert response.json() == {"id": event_id, "status": "draft"}
    with sessions() as session:
        event = session.get(Event, event_id)
        assert event.organizer_id == owner_id
        assert event.status == "draft"
        assert event.starts_at == START.replace(tzinfo=None)
    assert client.get("/api/events").json() == {"items": []}
    assert client.get(f"/api/events/{event_id}").status_code == 404
    assert publish(client, event_id, auth).json() == {"status": "published", "changed": True}
    assert publish(client, event_id, auth).json() == {"status": "published", "changed": False}
    listed = client.get("/api/events").json()["items"]
    assert len(listed) == 1 and listed[0]["id"] == event_id
    assert "organizer_id" not in str(listed)


def test_organizer_can_create_incomplete_draft_but_not_publish(api: tuple[TestClient, sessionmaker[Session]]) -> None:
    client, sessions = api
    _, auth = organizer(sessions)
    response = create(client, auth, {"title": "Incomplete", "capacity": 5})
    assert response.status_code == 201
    result = publish(client, response.json()["id"], auth)
    assert result.status_code == 409
    assert result.json()["code"] == "EVENT_NOT_PUBLISHABLE"


def test_online_event_does_not_require_location(api: tuple[TestClient, sessionmaker[Session]]) -> None:
    client, sessions = api
    _, auth = organizer(sessions)
    response = create(client, auth, draft_body(event_format="online", location=None))
    assert response.status_code == 201
    assert publish(client, response.json()["id"], auth).status_code == 200


def test_invalid_schedule_is_rejected_at_publication(api: tuple[TestClient, sessionmaker[Session]]) -> None:
    client, sessions = api
    _, auth = organizer(sessions)
    response = create(client, auth, draft_body(ends_at=(START - timedelta(minutes=1)).isoformat()))
    assert response.status_code == 201
    assert publish(client, response.json()["id"], auth).status_code == 409


@pytest.mark.parametrize("change", [
    {"title": " "},
    {"capacity": 0},
    {"event_format": "offline"},
    {"starts_at": "2026-12-01T09:00:00"},
    {"location": "a" * 241},
    {"organizer_id": "attacker"},
])
def test_invalid_event_body_returns_422(api: tuple[TestClient, sessionmaker[Session]], change: dict) -> None:
    client, sessions = api
    _, auth = organizer(sessions)
    assert create(client, auth, draft_body(**change)).status_code == 422


def test_unauthed_and_participant_cannot_create_or_publish(api: tuple[TestClient, sessionmaker[Session]]) -> None:
    client, sessions = api
    _, org = organizer(sessions)
    event_id = create(client, org).json()["id"]
    _, guest = participant(client)
    assert client.post("/api/events", json=draft_body()).status_code == 401
    assert client.post(f"/api/events/{event_id}/publish").status_code == 401
    assert create(client, guest).status_code == 403
    assert publish(client, event_id, guest).status_code == 403


def test_another_organizer_cannot_publish_event(api: tuple[TestClient, sessionmaker[Session]]) -> None:
    client, sessions = api
    _, owner = organizer(sessions)
    _, attacker = organizer(sessions, "another@example.com")
    event_id = create(client, owner).json()["id"]
    response = publish(client, event_id, attacker)
    assert response.status_code == 403
    assert response.json()["code"] == "FORBIDDEN"
    assert publish(client, 9999, owner).status_code == 404


def test_forged_organizer_claim_and_unknown_account_rejected(api: tuple[TestClient, sessionmaker[Session]]) -> None:
    client, sessions = api
    user_id, _ = participant(client)
    fake_role = issue_access_token(Principal(user_id, UserRole.ORGANIZER))
    unknown = issue_access_token(Principal("nonexistent-account", UserRole.ORGANIZER))
    for access_token in [fake_role, unknown]:
        response = create(client, {"Authorization": f"Bearer {access_token}"})
        assert response.status_code == 401


def test_stale_role_after_account_change_is_rejected(api: tuple[TestClient, sessionmaker[Session]]) -> None:
    client, sessions = api
    organizer_id, auth = organizer(sessions)
    with sessions.begin() as session:
        session.get(User, organizer_id).role = "participant"
    assert create(client, auth).status_code == 401


def test_organizer_can_checkin_confirmed_guest_without_reconfirmation(api: tuple[TestClient, sessionmaker[Session]]) -> None:
    client, sessions = api
    organizer_id, auth = organizer(sessions)
    guest_id, guest = participant(client)
    event_id = create(client, auth).json()["id"]
    assert publish(client, event_id, auth).status_code == 200
    registration = client.post(f"/api/events/{event_id}/registrations", json={}, headers=guest)
    assert registration.status_code == 201
    first = client.post(f"/api/events/{event_id}/checkins", headers=auth, json={"participant_id": guest_id})
    second = client.post(f"/api/events/{event_id}/checkins", headers=auth, json={"participant_id": guest_id})
    assert first.json() == {"checked_in": True}
    assert second.json() == {"checked_in": False}
    with sessions() as session:
        records = session.scalars(select(AttendanceRecord)).all()
        assert len(records) == 1
        assert records[0].registration_id == registration.json()["id"]
        assert records[0].checked_in_by == organizer_id


def test_only_owner_checks_in_and_participants_cannot(api: tuple[TestClient, sessionmaker[Session]]) -> None:
    client, sessions = api
    _, owner = organizer(sessions)
    _, stranger = organizer(sessions, "stranger@example.com")
    guest_id, guest = participant(client)
    event_id = create(client, owner).json()["id"]
    publish(client, event_id, owner)
    client.post(f"/api/events/{event_id}/registrations", json={}, headers=guest)
    path = f"/api/events/{event_id}/checkins"
    assert client.post(path, json={"participant_id": guest_id}).status_code == 401
    assert client.post(path, headers=guest, json={"participant_id": guest_id}).status_code == 403
    assert client.post(path, headers=stranger, json={"participant_id": guest_id}).status_code == 403
    with sessions() as session:
        assert session.scalars(select(AttendanceRecord)).all() == []


def test_cannot_checkin_waitlisted_unregistered_or_cancelled_guest(api: tuple[TestClient, sessionmaker[Session]]) -> None:
    client, sessions = api
    _, org = organizer(sessions)
    guest_a, auth_a = participant(client)
    guest_b, auth_b = participant(client, "waitlisted@example.com")
    event_id = create(client, org, draft_body(capacity=1)).json()["id"]
    assert publish(client, event_id, org).status_code == 200
    assert client.post(f"/api/events/{event_id}/registrations", json={}, headers=auth_a).status_code == 201
    waitlisted = client.post(f"/api/events/{event_id}/registrations", json={"join_waitlist": True}, headers=auth_b)
    assert waitlisted.json()["status"] == "waitlisted"
    path = f"/api/events/{event_id}/checkins"
    assert client.post(path, headers=org, json={"participant_id": guest_b}).status_code == 409
    assert client.post(path, headers=org, json={"participant_id": "absent"}).status_code == 409
    client.delete(f"/api/events/{event_id}/registrations/me", headers=auth_a)
    assert client.post(path, headers=org, json={"participant_id": guest_a}).status_code == 409


@pytest.mark.parametrize("body", [{}, {"participant_id": ""}, {"participant_id": " "}, {"participant_id": "x", "organizer_id": "fake"}])
def test_checkin_rejects_invalid_body(api: tuple[TestClient, sessionmaker[Session]], body: dict) -> None:
    client, sessions = api
    _, auth = organizer(sessions)
    event_id = create(client, auth).json()["id"]
    assert client.post(f"/api/events/{event_id}/checkins", headers=auth, json=body).status_code == 422


def test_missing_checkin_event_returns_404(api: tuple[TestClient, sessionmaker[Session]]) -> None:
    client, sessions = api
    _, auth = organizer(sessions)
    assert client.post("/api/events/9999/checkins", headers=auth, json={"participant_id": "guest"}).status_code == 404


def test_organizer_routes_visible_in_runtime_openapi(api: tuple[TestClient, sessionmaker[Session]]) -> None:
    client, sessions = api
    spec = client.get("/openapi.json").json()
    for path, method, operation_id in [
        ("/api/events", "post", "create_event_draft"),
        ("/api/events/{event_id}/publish", "post", "publish_event"),
        ("/api/events/{event_id}/checkins", "post", "check_in_participant"),
    ]:
        operation = spec["paths"][path][method]
        assert operation["security"] == [{"bearerAuth": []}]
        assert operation["operationId"] == operation_id
    assert "organizer_id" not in str(spec["paths"]["/api/events"]["post"]["requestBody"])
