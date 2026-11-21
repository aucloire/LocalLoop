from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.application.waitlist_offers import list_pending_waitlist_offers
from app.domain.models import Event, Registration, User, WaitlistOffer
from app.infrastructure.auth import Principal, UserRole, issue_access_token
from app.main import app

SECRET = "offer-discovery-test-secret-which-is-long-enough-2026"
PASSWORD = "long-example-password-for-tests"


@pytest.fixture
def api(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[tuple[TestClient, sessionmaker[Session]]]:
    monkeypatch.setenv("LOCALLOOP_DATABASE_PATH", str(tmp_path / "offers.sqlite3"))
    monkeypatch.setenv("LOCALLOOP_JWT_SECRET", SECRET)
    with TestClient(app) as client:
        yield client, app.state.sessions


def account(client: TestClient, email: str) -> tuple[str, dict[str, str]]:
    signup = client.post(
        "/api/auth/register", json={"email": email, "password": PASSWORD}
    )
    assert signup.status_code == 201
    login = client.post(
        "/api/auth/login", json={"email": email, "password": PASSWORD}
    )
    assert login.status_code == 200
    return signup.json()["id"], {
        "Authorization": f"Bearer {login.json()['access_token']}"
    }


def create_event(sessions: sessionmaker[Session], status: str = "published") -> int:
    with sessions.begin() as session:
        event = Event(
            title="Community Workshop", capacity=1,
            waitlist_enabled=True, status=status,
        )
        session.add(event)
        session.flush()
        return event.id


def register(client: TestClient, event_id: int, headers: dict[str, str],
             *, waitlist: bool = False) -> dict:
    response = client.post(
        f"/api/events/{event_id}/registrations",
        headers=headers,
        json={"join_waitlist": waitlist},
    )
    assert response.status_code == 201
    return response.json()


def create_pending_offer(
    client: TestClient, sessions: sessionmaker[Session]
) -> tuple[int, int, int, dict[str, str], dict[str, str]]:
    event_id = create_event(sessions)
    _, holder = account(client, "holder@example.com")
    waiting_id, waiting = account(client, "waiting@example.com")
    register(client, event_id, holder)
    registration = register(client, event_id, waiting, waitlist=True)
    assert registration["status"] == "waitlisted"
    cancelled = client.delete(
        f"/api/events/{event_id}/registrations/me", headers=holder
    )
    assert cancelled.status_code == 204
    with sessions() as session:
        offer = session.scalar(
            select(WaitlistOffer).where(
                WaitlistOffer.registration_id == registration["id"]
            )
        )
        assert offer is not None
        return event_id, registration["id"], offer.id, holder, waiting


def test_no_pending_offers_returns_empty_list(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, _ = api
    _, headers = account(client, "waiting@example.com")
    response = client.get("/api/waitlist-offers/me", headers=headers)
    assert response.status_code == 200
    assert response.json() == {"items": []}


def test_waitlisted_without_offer_returns_empty_list(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, sessions = api
    event_id = create_event(sessions)
    _, holder = account(client, "holder@example.com")
    _, waiting = account(client, "waiting@example.com")
    register(client, event_id, holder)
    register(client, event_id, waiting, waitlist=True)

    assert client.get("/api/waitlist-offers/me", headers=waiting).json() == {"items": []}


def test_live_offer_is_discoverable_and_expiration_is_utc(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, sessions = api
    event_id, _, offer_id, _, waiting = create_pending_offer(client, sessions)

    response = client.get("/api/waitlist-offers/me", headers=waiting)

    assert response.status_code == 200
    assert len(response.json()["items"]) == 1
    offer = response.json()["items"][0]
    assert set(offer) == {"id", "event_id", "status", "expires_at"}
    assert offer["id"] == offer_id
    assert offer["event_id"] == event_id
    assert offer["status"] == "pending"
    expiry = datetime.fromisoformat(offer["expires_at"])
    assert expiry.utcoffset() == timedelta(0)
    assert timedelta(hours=23) < expiry - datetime.now(UTC) <= timedelta(hours=24)


def test_other_accounts_cannot_discover_an_offer(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, sessions = api
    _, _, offer_id, holder, waiting = create_pending_offer(client, sessions)
    _, stranger = account(client, "stranger@example.com")

    for headers in (holder, stranger):
        response = client.get("/api/waitlist-offers/me", headers=headers)
        assert response.status_code == 200
        assert response.json() == {"items": []}
    assert client.get("/api/waitlist-offers/me", headers=waiting).json()["items"][0]["id"] == offer_id


def test_accepted_offer_disappears_from_pending_list(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, sessions = api
    _, _, offer_id, _, waiting = create_pending_offer(client, sessions)
    assert client.post(f"/api/waitlist-offers/{offer_id}/accept", headers=waiting).status_code == 200
    assert client.get("/api/waitlist-offers/me", headers=waiting).json() == {"items": []}


def test_cancelled_offer_disappears_from_pending_list(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, sessions = api
    event_id, _, _, _, waiting = create_pending_offer(client, sessions)
    assert client.delete(f"/api/events/{event_id}/registrations/me", headers=waiting).status_code == 204
    assert client.get("/api/waitlist-offers/me", headers=waiting).json() == {"items": []}


def test_expired_offer_hidden_without_changing_database(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, sessions = api
    _, registration_id, offer_id, _, waiting = create_pending_offer(client, sessions)
    with sessions.begin() as session:
        offer = session.get(WaitlistOffer, offer_id)
        offer.expires_at = datetime.now(UTC).replace(tzinfo=None) - timedelta(minutes=1)

    assert client.get("/api/waitlist-offers/me", headers=waiting).json() == {"items": []}
    with sessions() as session:
        assert session.get(WaitlistOffer, offer_id).status == "pending"
        assert session.get(Registration, registration_id).status == "waitlisted"


@pytest.mark.parametrize("status", ["draft", "cancelled"])
def test_unpublished_event_offers_are_not_listed(
    api: tuple[TestClient, sessionmaker[Session]], status: str,
) -> None:
    client, sessions = api
    event_id, _, offer_id, _, waiting = create_pending_offer(client, sessions)
    with sessions.begin() as session:
        session.get(Event, event_id).status = status

    assert client.get("/api/waitlist-offers/me", headers=waiting).json() == {"items": []}
    with sessions() as session:
        assert session.get(WaitlistOffer, offer_id).status == "pending"


def test_offers_are_ordered_by_expiration(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, sessions = api
    _, _, first_offer_id, _, waiting = create_pending_offer(client, sessions)
    second_event_id = create_event(sessions)
    _, second_holder = account(client, "second-holder@example.com")
    register(client, second_event_id, second_holder)
    second_registration = register(client, second_event_id, waiting, waitlist=True)
    assert client.delete(
        f"/api/events/{second_event_id}/registrations/me", headers=second_holder
    ).status_code == 204

    with sessions.begin() as session:
        second_offer = session.scalar(
            select(WaitlistOffer).where(
                WaitlistOffer.registration_id == second_registration["id"]
            )
        )
        assert second_offer is not None
        second_offer_id = second_offer.id
        session.get(WaitlistOffer, first_offer_id).expires_at = (
            datetime.now(UTC).replace(tzinfo=None) + timedelta(hours=12)
        )
        second_offer.expires_at = (
            datetime.now(UTC).replace(tzinfo=None) + timedelta(hours=1)
        )

    response = client.get("/api/waitlist-offers/me", headers=waiting)
    assert response.status_code == 200
    assert [item["id"] for item in response.json()["items"]] == [
        second_offer_id, first_offer_id,
    ]


def test_missing_authorization_is_rejected(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, _ = api
    assert client.get("/api/waitlist-offers/me").status_code == 401


def test_forged_subject_without_account_is_rejected(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, _ = api
    token = issue_access_token(Principal("missing-account", UserRole.PARTICIPANT))
    response = client.get(
        "/api/waitlist-offers/me", headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 401


def test_role_changed_after_token_issue_is_rejected(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, sessions = api
    user_id, headers = account(client, "waiting@example.com")
    with sessions.begin() as session:
        session.get(User, user_id).role = "organizer"
    assert client.get("/api/waitlist-offers/me", headers=headers).status_code == 401


def test_organizer_account_cannot_use_participant_offer_discovery(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, sessions = api
    user_id, _ = account(client, "organizer@example.com")
    with sessions.begin() as session:
        session.get(User, user_id).role = "organizer"
    token = issue_access_token(Principal(user_id, UserRole.ORGANIZER))
    response = client.get(
        "/api/waitlist-offers/me", headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 403


def test_runtime_openapi_has_protected_offer_discovery(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, _ = api
    spec = client.get("/openapi.json").json()
    operation = spec["paths"]["/api/waitlist-offers/me"]["get"]
    assert operation["operationId"] == "list_my_waitlist_offers"
    assert operation["security"] == [{"bearerAuth": []}]
    assert "200" in operation["responses"]
    assert "401" in operation["responses"]
    assert "403" in operation["responses"]
    assert {"items": []} == client.get("/api/waitlist-offers/me", headers=account(client, "new@example.com")[1]).json()


def test_service_rejects_blank_participant_id(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    _, sessions = api
    with pytest.raises(ValueError):
        list_pending_waitlist_offers(sessions, " ")
