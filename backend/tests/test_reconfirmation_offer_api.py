from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.domain.models import (
    Event,
    Reconfirmation,
    Registration,
    User,
    WaitlistOffer,
    WaitlistOfferStatus,
)
from app.infrastructure.auth import Principal, UserRole, issue_access_token
from app.main import app

SECRET = "reconfirmation-and-waitlist-api-integration-test-secret"
PASSWORD = "unique-test-password-for-localloop"


@pytest.fixture
def api(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[tuple[TestClient, sessionmaker[Session]]]:
    monkeypatch.setenv("LOCALLOOP_JWT_SECRET", SECRET)
    monkeypatch.setenv("LOCALLOOP_DATABASE_PATH", str(tmp_path / "attendance-api.sqlite3"))
    with TestClient(app) as client:
        yield client, app.state.sessions


def account(client: TestClient, name: str) -> tuple[str, dict[str, str]]:
    email = f"{name}@example.com"
    registered = client.post(
        "/api/auth/register", json={"email": email, "password": PASSWORD}
    )
    assert registered.status_code == 201
    login = client.post("/api/auth/login", json={"email": email, "password": PASSWORD})
    assert login.status_code == 200
    return registered.json()["id"], {"Authorization": f"Bearer {login.json()['access_token']}"}


def create_event(
    sessions: sessionmaker[Session], *, capacity: int = 1,
    waitlist_enabled: bool = True, status: str = "published",
) -> int:
    with sessions.begin() as session:
        event = Event(
            title="Community Event", capacity=capacity,
            waitlist_enabled=waitlist_enabled, status=status,
        )
        session.add(event)
        session.flush()
        return event.id


def register(client: TestClient, event_id: int, headers: dict[str, str],
             *, waitlist: bool = False):
    return client.post(
        f"/api/events/{event_id}/registrations",
        json={"join_waitlist": waitlist}, headers=headers,
    )


def reconfirm(client: TestClient, event_id: int, headers: dict[str, str], intent: str):
    return client.patch(
        f"/api/events/{event_id}/reconfirmation/me",
        json={"intent": intent}, headers=headers,
    )


def setup_offer(
    client: TestClient, sessions: sessionmaker[Session]
) -> tuple[int, int, int, dict[str, str], dict[str, str]]:
    event_id = create_event(sessions)
    _, holder = account(client, "holder")
    recipient_id, recipient = account(client, "recipient")
    assert register(client, event_id, holder).status_code == 201
    registration_id = register(client, event_id, recipient, waitlist=True).json()["id"]
    assert client.delete(
        f"/api/events/{event_id}/registrations/me", headers=holder
    ).status_code == 204
    with sessions() as session:
        offer = session.scalar(
            select(WaitlistOffer).where(WaitlistOffer.registration_id == registration_id)
        )
        assert offer is not None
        assert offer.status == WaitlistOfferStatus.PENDING.value
        assert session.get(Registration, registration_id).participant_id == recipient_id
        return event_id, registration_id, offer.id, holder, recipient


def test_reconfirmation_records_and_updates_own_intention(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, sessions = api
    event_id = create_event(sessions)
    participant_id, headers = account(client, "attendee")
    registration_id = register(client, event_id, headers).json()["id"]

    assert reconfirm(client, event_id, headers, "attending").json() == {
        "intent": "attending", "changed": True,
    }
    with sessions() as session:
        original = session.scalar(select(Reconfirmation))
        assert original.registration_id == registration_id
        original_id, original_time = original.id, original.responded_at

    assert reconfirm(client, event_id, headers, "attending").json() == {
        "intent": "attending", "changed": False,
    }
    with sessions() as session:
        assert session.scalar(select(Reconfirmation)).responded_at == original_time

    assert reconfirm(client, event_id, headers, "unsure").json() == {
        "intent": "unsure", "changed": True,
    }
    with sessions() as session:
        record = session.scalar(select(Reconfirmation))
        assert record.id == original_id
        assert record.intent == "unsure"
        assert session.get(Registration, registration_id).participant_id == participant_id
        assert session.get(Registration, registration_id).status == "confirmed"
        assert session.scalar(select(func.count(Reconfirmation.id))) == 1


def test_not_attending_does_not_cancel_or_release_seat(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, sessions = api
    event_id = create_event(sessions)
    _, attendee = account(client, "attendee")
    _, next_user = account(client, "next")
    registration_id = register(client, event_id, attendee).json()["id"]
    assert register(client, event_id, next_user, waitlist=True).status_code == 201

    assert reconfirm(client, event_id, attendee, "not_attending").json() == {
        "intent": "not_attending", "changed": True,
    }
    with sessions() as session:
        assert session.get(Registration, registration_id).status == "confirmed"
        assert session.scalar(select(func.count(WaitlistOffer.id))) == 0
    assert register(client, event_id, next_user).status_code == 409


def test_no_reconfirmation_does_not_change_registration(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, sessions = api
    event_id = create_event(sessions)
    _, attendee = account(client, "attendee")
    registration_id = register(client, event_id, attendee).json()["id"]
    with sessions() as session:
        assert session.get(Registration, registration_id).status == "confirmed"
        assert session.scalar(select(func.count(Reconfirmation.id))) == 0


@pytest.mark.parametrize("state", ["waitlisted", "cancelled"])
def test_reconfirmation_requires_confirmed_registration(
    api: tuple[TestClient, sessionmaker[Session]], state: str
) -> None:
    client, sessions = api
    event_id = create_event(sessions)
    _, holder = account(client, "holder")
    _, attendee = account(client, "attendee")
    register(client, event_id, holder)
    assert register(client, event_id, attendee, waitlist=True).status_code == 201
    if state == "cancelled":
        client.delete(f"/api/events/{event_id}/registrations/me", headers=attendee)

    response = reconfirm(client, event_id, attendee, "attending")
    assert response.status_code == 409
    assert response.json()["code"] == "RECONFIRMATION_UNAVAILABLE"


def test_reconfirmation_missing_and_unpublished_events(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, sessions = api
    attendee_id, attendee = account(client, "attendee")
    response = reconfirm(client, 999, attendee, "attending")
    assert response.status_code == 404
    assert response.json()["code"] == "EVENT_NOT_FOUND"

    event_id = create_event(sessions, status="draft")
    with sessions.begin() as session:
        session.add(Registration(event_id=event_id, participant_id=attendee_id, status="confirmed"))
    assert reconfirm(client, event_id, attendee, "attending").status_code == 409


@pytest.mark.parametrize("payload", [
    {}, {"intent": "maybe"}, {"intent": "attending", "participant_id": "another"},
])
def test_invalid_reconfirmation_payload_is_rejected(
    api: tuple[TestClient, sessionmaker[Session]], payload: dict,
) -> None:
    client, sessions = api
    event_id = create_event(sessions)
    _, attendee = account(client, "attendee")
    register(client, event_id, attendee)
    response = client.patch(
        f"/api/events/{event_id}/reconfirmation/me", json=payload, headers=attendee,
    )
    assert response.status_code == 422
    with sessions() as session:
        assert session.scalar(select(func.count(Reconfirmation.id))) == 0


def test_offer_acceptance_confirms_recipient_and_is_idempotent(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, sessions = api
    event_id, registration_id, offer_id, _, recipient = setup_offer(client, sessions)
    url = f"/api/waitlist-offers/{offer_id}/accept"
    assert client.post(url, headers=recipient).json() == {"accepted": True}
    assert client.post(url, headers=recipient).json() == {"accepted": False}
    with sessions() as session:
        assert session.get(Registration, registration_id).status == "confirmed"
        assert session.get(WaitlistOffer, offer_id).status == "accepted"
        confirmed = session.scalar(select(func.count(Registration.id)).where(
            Registration.event_id == event_id, Registration.status == "confirmed"
        ))
        assert confirmed == 1


def test_other_participant_cannot_accept_or_discover_offer(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, sessions = api
    _, _, offer_id, holder, recipient = setup_offer(client, sessions)
    _, stranger = account(client, "stranger")
    url = f"/api/waitlist-offers/{offer_id}/accept"
    for actor in (holder, stranger):
        response = client.post(url, headers=actor)
        assert response.status_code == 404
        assert response.json() == {"code": "OFFER_NOT_FOUND", "message": "Waitlist offer not found"}
    with sessions() as session:
        assert session.get(WaitlistOffer, offer_id).status == "pending"
    assert client.post(url, headers=recipient).status_code == 200


def test_expired_offer_transitions_and_allocates_to_next_waiting_user(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, sessions = api
    event_id = create_event(sessions)
    _, holder = account(client, "holder")
    _, first = account(client, "first")
    _, second = account(client, "second")
    register(client, event_id, holder)
    first_registration = register(client, event_id, first, waitlist=True).json()["id"]
    second_registration = register(client, event_id, second, waitlist=True).json()["id"]
    client.delete(f"/api/events/{event_id}/registrations/me", headers=holder)
    with sessions.begin() as session:
        first_offer = session.scalar(
            select(WaitlistOffer).where(WaitlistOffer.registration_id == first_registration)
        )
        assert first_offer is not None
        offer_id = first_offer.id
        first_offer.expires_at = datetime.now(UTC).replace(tzinfo=None) - timedelta(seconds=1)

    expired = client.post(f"/api/waitlist-offers/{offer_id}/accept", headers=first)
    assert expired.status_code == 409
    assert expired.json()["code"] == "OFFER_EXPIRED"
    with sessions() as session:
        assert session.get(WaitlistOffer, offer_id).status == "expired"
        assert session.get(Registration, first_registration).status == "cancelled"
        next_offer = session.scalar(select(WaitlistOffer).where(
            WaitlistOffer.registration_id == second_registration,
            WaitlistOffer.status == "pending",
        ))
        assert next_offer is not None
        next_offer_id = next_offer.id
    assert client.post(f"/api/waitlist-offers/{next_offer_id}/accept", headers=second).json() == {"accepted": True}


def test_cancelled_offer_cannot_be_accepted(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, sessions = api
    event_id, _, offer_id, _, recipient = setup_offer(client, sessions)
    assert client.delete(
        f"/api/events/{event_id}/registrations/me", headers=recipient
    ).status_code == 204
    response = client.post(f"/api/waitlist-offers/{offer_id}/accept", headers=recipient)
    assert response.status_code == 409
    assert response.json()["code"] == "OFFER_UNAVAILABLE"


def test_missing_offer_returns_not_found(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, _ = api
    _, recipient = account(client, "recipient")
    response = client.post("/api/waitlist-offers/999/accept", headers=recipient)
    assert response.status_code == 404
    assert response.json()["code"] == "OFFER_NOT_FOUND"


@pytest.mark.parametrize("url", [
    "/api/events/1/reconfirmation/me", "/api/waitlist-offers/1/accept",
])
def test_authenticated_routes_reject_missing_token(
    api: tuple[TestClient, sessionmaker[Session]], url: str,
) -> None:
    client, _ = api
    response = (client.patch(url, json={"intent": "attending"})
                if "reconfirmation" in url else client.post(url))
    assert response.status_code == 401


def test_signed_token_for_unknown_account_is_rejected_on_both_routes(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, sessions = api
    event_id = create_event(sessions)
    token = issue_access_token(Principal("not-an-account", UserRole.PARTICIPANT))
    headers = {"Authorization": f"Bearer {token}"}
    assert reconfirm(client, event_id, headers, "attending").status_code == 401
    assert client.post("/api/waitlist-offers/1/accept", headers=headers).status_code == 401


def test_organizer_account_cannot_use_participant_routes(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, sessions = api
    event_id = create_event(sessions)
    organizer_id, _ = account(client, "organizer")
    with sessions.begin() as session:
        session.get(User, organizer_id).role = "organizer"
    organizer_token = issue_access_token(Principal(organizer_id, UserRole.ORGANIZER))
    headers = {"Authorization": f"Bearer {organizer_token}"}
    assert reconfirm(client, event_id, headers, "attending").status_code == 403
    assert client.post("/api/waitlist-offers/1/accept", headers=headers).status_code == 403


def test_stale_account_role_is_rejected_on_both_routes(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, sessions = api
    event_id = create_event(sessions)
    user_id, headers = account(client, "attendee")
    with sessions.begin() as session:
        session.get(User, user_id).role = "organizer"
    assert reconfirm(client, event_id, headers, "attending").status_code == 401
    assert client.post("/api/waitlist-offers/1/accept", headers=headers).status_code == 401


def test_concurrent_acceptance_changes_offer_once(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, sessions = api
    _, _, offer_id, _, recipient = setup_offer(client, sessions)
    url = f"/api/waitlist-offers/{offer_id}/accept"
    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(lambda _: client.post(url, headers=recipient), range(2)))
    assert [x.status_code for x in responses] == [200, 200]
    assert sorted(x.json()["accepted"] for x in responses) == [False, True]


def test_new_routes_are_present_in_runtime_openapi(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, _ = api
    paths = client.get("/openapi.json").json()["paths"]
    for path, method, operation_id in (
        ("/api/events/{event_id}/reconfirmation/me", "patch", "reconfirm_my_attendance"),
        ("/api/waitlist-offers/{offer_id}/accept", "post", "accept_my_waitlist_offer"),
    ):
        spec = paths[path][method]
        assert spec["operationId"] == operation_id
        assert spec["security"] == [{"bearerAuth": []}]
        assert "401" in spec["responses"]
        assert "403" in spec["responses"]
        assert "409" in spec["responses"]
