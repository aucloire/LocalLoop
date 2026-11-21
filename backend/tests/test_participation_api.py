from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.domain.models import Event, Registration, User, WaitlistOffer, WaitlistOfferStatus
from app.infrastructure.auth import Principal, UserRole, issue_access_token
from app.main import app

SECRET = "participation-integration-test-secret-2026-not-for-production"
PASSWORD = "a-strong-example-password-123"


@pytest.fixture
def api(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[tuple[TestClient, sessionmaker[Session]]]:
    monkeypatch.setenv("LOCALLOOP_DATABASE_PATH", str(tmp_path / "participation-api.sqlite3"))
    monkeypatch.setenv("LOCALLOOP_JWT_SECRET", SECRET)
    with TestClient(app) as client:
        yield client, app.state.sessions


def account(client: TestClient, email: str) -> tuple[str, dict[str, str]]:
    response = client.post(
        "/api/auth/register", json={"email": email, "password": PASSWORD}
    )
    assert response.status_code == 201
    user_id = response.json()["id"]
    login = client.post("/api/auth/login", json={"email": email, "password": PASSWORD})
    assert login.status_code == 200
    return user_id, {"Authorization": f"Bearer {login.json()['access_token']}"}


def event(sessions: sessionmaker[Session], *, capacity: int = 1,
          status: str = "published", waitlist_enabled: bool = False) -> int:
    with sessions.begin() as session:
        model = Event(
            title="LocalLoop Community Workshop",
            capacity=capacity,
            status=status,
            waitlist_enabled=waitlist_enabled,
        )
        session.add(model)
        session.flush()
        return model.id


def post(client: TestClient, event_id: int, headers: dict[str, str],
         body: dict | None = None):
    return client.post(
        f"/api/events/{event_id}/registrations",
        json={} if body is None else body,
        headers=headers,
    )


def delete(client: TestClient, event_id: int, headers: dict[str, str]):
    return client.delete(f"/api/events/{event_id}/registrations/me", headers=headers)


def test_authenticated_registration_returns_contract_and_own_identity(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, sessions = api
    user_id, headers = account(client, "first@example.com")
    event_id = event(sessions)

    response = post(client, event_id, headers)

    assert response.status_code == 201
    result = response.json()
    assert result == {"id": result["id"], "event_id": event_id, "status": "confirmed"}
    with sessions() as session:
        registration = session.get(Registration, result["id"])
        assert registration.participant_id == user_id


def test_full_event_offers_opt_in_waitlist_only(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, sessions = api
    event_id = event(sessions, waitlist_enabled=True)
    _, first = account(client, "first@example.com")
    _, second = account(client, "second@example.com")
    assert post(client, event_id, first).json()["status"] == "confirmed"

    full = post(client, event_id, second)
    assert full.status_code == 409
    assert full.json()["code"] == "EVENT_FULL"

    queued = post(client, event_id, second, {"join_waitlist": True})
    assert queued.status_code == 201
    assert queued.json()["status"] == "waitlisted"


def test_disabled_waitlist_refuses_opt_in(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, sessions = api
    event_id = event(sessions)
    _, first = account(client, "first@example.com")
    _, second = account(client, "second@example.com")
    assert post(client, event_id, first).status_code == 201
    assert post(client, event_id, second, {"join_waitlist": True}).status_code == 409


def test_duplicate_registration_is_conflict(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, sessions = api
    event_id = event(sessions, capacity=2)
    _, headers = account(client, "first@example.com")
    assert post(client, event_id, headers).status_code == 201
    response = post(client, event_id, headers)
    assert response.status_code == 409
    assert response.json()["code"] == "DUPLICATE_REGISTRATION"


@pytest.mark.parametrize("status", ["draft", "cancelled"])
def test_unpublished_events_are_closed(
    api: tuple[TestClient, sessionmaker[Session]], status: str
) -> None:
    client, sessions = api
    event_id = event(sessions, status=status)
    _, headers = account(client, "first@example.com")
    result = post(client, event_id, headers)
    assert result.status_code == 409
    assert result.json()["code"] == "REGISTRATION_CLOSED"


def test_missing_event_returns_404_for_registration_and_cancellation(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, _ = api
    _, headers = account(client, "first@example.com")
    assert post(client, 999, headers).json() == {
        "code": "EVENT_NOT_FOUND", "message": "Event not found"
    }
    assert post(client, 999, headers).status_code == 404
    assert delete(client, 999, headers).status_code == 404


def test_cancel_confirmed_registration_releases_capacity_and_is_idempotent(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, sessions = api
    event_id = event(sessions)
    first_id, first = account(client, "first@example.com")
    _, second = account(client, "second@example.com")
    original_id = post(client, event_id, first).json()["id"]

    first_cancel = delete(client, event_id, first)
    assert first_cancel.status_code == 204
    assert first_cancel.content == b""
    assert delete(client, event_id, first).status_code == 204
    assert post(client, event_id, second).status_code == 201

    with sessions() as session:
        old = session.get(Registration, original_id)
        assert old.participant_id == first_id
        assert old.status == "cancelled"
        assert session.scalar(select(func.count(Registration.id))) == 2


def test_cancel_waitlisted_registration_preserves_history(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, sessions = api
    event_id = event(sessions, waitlist_enabled=True)
    _, first = account(client, "first@example.com")
    _, second = account(client, "second@example.com")
    assert post(client, event_id, first).status_code == 201
    waiting_id = post(client, event_id, second, {"join_waitlist": True}).json()["id"]

    assert delete(client, event_id, second).status_code == 204
    with sessions() as session:
        assert session.get(Registration, waiting_id).status == "cancelled"


def test_cancel_other_persons_registration_is_not_authorized(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, sessions = api
    event_id = event(sessions)
    _, first = account(client, "first@example.com")
    _, second = account(client, "second@example.com")
    saved_id = post(client, event_id, first).json()["id"]

    response = delete(client, event_id, second)
    assert response.status_code == 404
    assert response.json()["code"] == "REGISTRATION_NOT_FOUND"
    with sessions() as session:
        assert session.get(Registration, saved_id).status == "confirmed"


def test_cancellation_and_reregistration_creates_new_record(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, sessions = api
    event_id = event(sessions)
    _, headers = account(client, "first@example.com")
    first_id = post(client, event_id, headers).json()["id"]
    assert delete(client, event_id, headers).status_code == 204
    second_id = post(client, event_id, headers).json()["id"]
    assert first_id != second_id
    with sessions() as session:
        assert session.get(Registration, first_id).status == "cancelled"
        assert session.get(Registration, second_id).status == "confirmed"


def test_cancellation_offers_free_seat_to_waitlist_in_fifo_order(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, sessions = api
    event_id = event(sessions, waitlist_enabled=True)
    _, first = account(client, "first@example.com")
    _, second = account(client, "second@example.com")
    _, third = account(client, "third@example.com")
    assert post(client, event_id, first).status_code == 201
    waiting_id = post(client, event_id, second, {"join_waitlist": True}).json()["id"]
    assert delete(client, event_id, first).status_code == 204

    with sessions() as session:
        offer = session.scalar(
            select(WaitlistOffer).where(WaitlistOffer.registration_id == waiting_id)
        )
        assert offer is not None and offer.status == WaitlistOfferStatus.PENDING.value
    assert post(client, event_id, third).status_code == 409


@pytest.mark.parametrize("method", ["post", "delete"])
def test_participation_requires_access_token(
    api: tuple[TestClient, sessionmaker[Session]], method: str
) -> None:
    client, sessions = api
    event_id = event(sessions)
    url = (f"/api/events/{event_id}/registrations" if method == "post"
           else f"/api/events/{event_id}/registrations/me")
    response = getattr(client, method)(url)
    assert response.status_code == 401
    assert response.json()["code"] == "UNAUTHORIZED"


@pytest.mark.parametrize("method", ["post", "delete"])
def test_nonexistent_signed_account_cannot_act(
    api: tuple[TestClient, sessionmaker[Session]], method: str
) -> None:
    client, sessions = api
    event_id = event(sessions)
    token = issue_access_token(Principal("no-such-account", UserRole.PARTICIPANT))
    headers = {"Authorization": f"Bearer {token}"}
    response = post(client, event_id, headers) if method == "post" else delete(client, event_id, headers)
    assert response.status_code == 401


@pytest.mark.parametrize("method", ["post", "delete"])
def test_account_role_change_invalidates_participation_access(
    api: tuple[TestClient, sessionmaker[Session]], method: str
) -> None:
    client, sessions = api
    event_id = event(sessions)
    user_id, headers = account(client, "first@example.com")
    with sessions.begin() as session:
        session.get(User, user_id).role = "organizer"
    response = post(client, event_id, headers) if method == "post" else delete(client, event_id, headers)
    assert response.status_code == 401


@pytest.mark.parametrize("method", ["post", "delete"])
def test_organizers_cannot_use_participant_routes(
    api: tuple[TestClient, sessionmaker[Session]], method: str
) -> None:
    client, sessions = api
    event_id = event(sessions)
    user_id, _ = account(client, "first@example.com")
    with sessions.begin() as session:
        session.get(User, user_id).role = "organizer"
    token = issue_access_token(Principal(user_id, UserRole.ORGANIZER))
    headers = {"Authorization": f"Bearer {token}"}
    response = post(client, event_id, headers) if method == "post" else delete(client, event_id, headers)
    assert response.status_code == 403
    assert response.json()["code"] == "FORBIDDEN"


def test_client_cannot_submit_another_participant_id(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, sessions = api
    event_id = event(sessions)
    _, headers = account(client, "first@example.com")
    response = post(client, event_id, headers, {"participant_id": "anyone-else"})
    assert response.status_code == 422
    with sessions() as session:
        assert session.scalar(select(func.count(Registration.id))) == 0


def test_invalid_event_ids_are_rejected_by_fastapi(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, _ = api
    _, headers = account(client, "first@example.com")
    assert post(client, 0, headers).status_code == 422
    assert delete(client, 0, headers).status_code == 422


def test_routes_publish_bearer_security_and_operation_ids(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    spec = api[0].get("/openapi.json").json()
    for path, method, name in (
        ("/api/events/{event_id}/registrations", "post", "create_registration"),
        ("/api/events/{event_id}/registrations/me", "delete", "cancel_my_registration"),
    ):
        operation = spec["paths"][path][method]
        assert operation["operationId"] == name
        assert operation["security"] == [{"bearerAuth": []}]


@pytest.mark.parametrize("method", ["post", "delete"])
def test_participation_fails_closed_without_jwt_configuration(
    api: tuple[TestClient, sessionmaker[Session]],
    monkeypatch: pytest.MonkeyPatch,
    method: str,
) -> None:
    client, sessions = api
    event_id = event(sessions)
    _, headers = account(client, "first@example.com")
    monkeypatch.delenv("LOCALLOOP_JWT_SECRET")
    response = post(client, event_id, headers) if method == "post" else delete(client, event_id, headers)
    assert response.status_code == 503
    assert response.json() == {
        "code": "AUTH_UNAVAILABLE", "message": "Authentication is not configured"
    }
