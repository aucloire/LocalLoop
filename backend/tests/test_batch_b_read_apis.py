"""Batch B regression coverage for account-scoped read models and profile naming."""
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.domain.models import Event, User
from app.infrastructure.auth import Principal, UserRole, issue_access_token
from app.main import app

PASSWORD = "long-batch-b-secret-passphrase"
SECRET = "test-signing-key-that-has-more-than-thirty-two-bytes"


@pytest.fixture
def api(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[TestClient, sessionmaker[Session]]]:
    monkeypatch.setenv("LOCALLOOP_DATABASE_PATH", str(tmp_path / "batch-b.sqlite3"))
    monkeypatch.setenv("LOCALLOOP_JWT_SECRET", SECRET)
    with TestClient(app) as client:
        yield client, app.state.sessions


def signup(client: TestClient, handle: str, role: str = "participant", name: str | None = None):
    payload = {"email": f"{handle}@example.com", "password": PASSWORD, "role": role}
    if name is not None:
        payload["full_name"] = name
    registered = client.post("/api/auth/register", json=payload)
    assert registered.status_code == 201, registered.text
    logged_in = client.post("/api/auth/login", json={"email": payload["email"], "password": PASSWORD})
    assert logged_in.status_code == 200, logged_in.text
    return registered.json()["id"], {"Authorization": "Bearer " + logged_in.json()["access_token"]}


def event(client: TestClient, owner: dict, title: str = "LocalLoop Event", capacity: int = 3, publish: bool = True):
    start = datetime.now(UTC) + timedelta(days=7)
    created = client.post("/api/events", headers=owner, json={
        "title": title, "capacity": capacity, "waitlist_enabled": True,
        "event_format": "in_person", "location": "Local Hall",
        "starts_at": start.isoformat(), "ends_at": (start + timedelta(hours=2)).isoformat(),
    })
    assert created.status_code == 201, created.text
    event_id = created.json()["id"]
    if publish:
        published = client.post(f"/api/events/{event_id}/publish", headers=owner)
        assert published.status_code == 200, published.text
    return event_id


def register(client: TestClient, event_id: int, participant: dict, wait: bool = False) -> int:
    response = client.post(f"/api/events/{event_id}/registrations", headers=participant,
        json={"join_waitlist": wait})
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_profile_signup_accepts_optional_name_for_both_roles(api):
    client, sessions = api
    for role in ("participant", "organizer"):
        id_, token = signup(client, role + "named", role, "  Alex Test  ")
        response = client.get("/api/users/me", headers=token)
        assert response.status_code == 200
        assert response.json() == {"id": id_, "email": role + "named@example.com", "full_name": "Alex Test", "role": role}
        with sessions() as session:
            assert session.get(User, id_).full_name == "Alex Test"
    _, old_token = signup(client, "oldname")
    assert client.get("/api/users/me", headers=old_token).json()["full_name"] is None


@pytest.mark.parametrize("bad", [" ", "", "x" * 121])
def test_registration_rejects_invalid_names(api, bad):
    client, _ = api
    response = client.post("/api/auth/register", json={
        "email": "person@example.com", "password": PASSWORD, "full_name": bad,
    })
    assert response.status_code == 422


def test_profile_changes_name_but_cannot_change_role_or_email(api):
    client, sessions = api
    id_, headers = signup(client, "owner", "organizer", "Old Name")
    response = client.patch("/api/users/me", json={"full_name": "  New Name  "}, headers=headers)
    assert response.status_code == 200
    assert response.json()["full_name"] == "New Name"
    for illegal in ({"role": "participant"}, {"email": "bad@example.com"}, {}, {"full_name": "  "}):
        assert client.patch("/api/users/me", json=illegal, headers=headers).status_code == 422
    assert client.patch("/api/users/me", json={"full_name": None}, headers=headers).json()["full_name"] is None
    with sessions() as session:
        user = session.get(User, id_)
        assert user.role == "organizer"
        assert user.email == "owner@example.com"


def test_profile_requires_live_and_consistent_account(api):
    client, sessions = api
    assert client.get("/api/users/me").status_code == 401
    assert client.patch("/api/users/me", json={"full_name": "Hi"}).status_code == 401
    missing = issue_access_token(Principal("unknown-person", UserRole.PARTICIPANT))
    assert client.get("/api/users/me", headers={"Authorization": "Bearer " + missing}).status_code == 401
    id_, headers = signup(client, "stale")
    with sessions.begin() as session:
        session.get(User, id_).role = "organizer"
    assert client.get("/api/users/me", headers=headers).status_code == 401
    assert client.patch("/api/users/me", json={"full_name": "Oops"}, headers=headers).status_code == 401


def test_my_registrations_include_status_history_and_reconfirmation(api):
    client, _ = api
    _, owner = signup(client, "organizer", "organizer")
    _, participant = signup(client, "participant")
    first = event(client, owner, "First")
    second = event(client, owner, "Second")
    first_id = register(client, first, participant)
    second_id = register(client, second, participant)
    assert client.patch(f"/api/events/{first}/reconfirmation/me", headers=participant,
        json={"intent": "attending"}).status_code == 200
    assert client.delete(f"/api/events/{second}/registrations/me", headers=participant).status_code == 204
    records = client.get("/api/registrations/me", headers=participant)
    assert records.status_code == 200
    assert [i["id"] for i in records.json()["items"]] == [second_id, first_id]
    by_id = {x["id"]: x for x in records.json()["items"]}
    assert by_id[first_id]["event_title"] == "First"
    assert by_id[first_id]["event_location"] == "Local Hall"
    assert by_id[first_id]["event_starts_at"].endswith("Z")
    assert by_id[first_id]["reconfirmation_intent"] == "attending"
    assert by_id[first_id]["registered_at"].endswith("Z")
    assert by_id[first_id]["checked_in_at"] is None
    assert by_id[second_id]["status"] == "cancelled"
    assert client.get(f"/api/registrations/me/{second_id}", headers=participant).json() == by_id[second_id]


def test_my_registration_details_hide_others(api):
    client, _ = api
    _, owner = signup(client, "organizer", "organizer")
    _, first = signup(client, "first")
    _, second = signup(client, "second")
    event_id = event(client, owner)
    registration_id = register(client, event_id, first)
    assert client.get(f"/api/registrations/me/{registration_id}", headers=second).status_code == 404
    assert client.get("/api/registrations/me", headers=second).json() == {"items": []}
    assert client.get("/api/registrations/me", headers=owner).status_code == 403
    assert client.get("/api/registrations/me").status_code == 401
    assert client.get("/api/registrations/me/0", headers=first).status_code == 422


def test_organizer_events_include_private_drafts_and_cancelled_but_only_own(api):
    client, _ = api
    _, owner = signup(client, "owner", "organizer")
    _, other = signup(client, "other", "organizer")
    _, user = signup(client, "user")
    draft_id = event(client, owner, "Private Draft", publish=False)
    public_id = event(client, owner, "Public")
    foreign_id = event(client, other, "Foreign")
    assert client.post(f"/api/events/{public_id}/cancel", headers=owner, json={"reason": "Cancelled"}).status_code == 200
    data = client.get("/api/organizer/events", headers=owner).json()["items"]
    assert [item["id"] for item in data] == [public_id, draft_id]
    assert [item["status"] for item in data] == ["cancelled", "draft"]
    own_detail = client.get(f"/api/organizer/events/{draft_id}", headers=owner)
    assert own_detail.status_code == 200
    assert own_detail.json()["title"] == "Private Draft"
    assert own_detail.json()["waitlist_enabled"] is True
    assert own_detail.json()["location"] == "Local Hall"
    assert client.get(f"/api/organizer/events/{draft_id}", headers=other).status_code == 403
    assert client.get("/api/organizer/events/99999", headers=owner).status_code == 404
    assert foreign_id not in [item["id"] for item in data]
    assert client.get("/api/organizer/events", headers=user).status_code == 403
    assert client.get("/api/organizer/events").status_code == 401


def test_roster_and_summary_are_owner_only_and_track_real_participation(api):
    client, _ = api
    _, owner = signup(client, "owner", "organizer")
    _, foreign = signup(client, "foreign", "organizer")
    first_id, first = signup(client, "first", name="First Guest")
    second_id, second = signup(client, "second", name="Second Guest")
    third_id, third = signup(client, "third")
    event_id = event(client, owner, capacity=2)
    first_reg = register(client, event_id, first)
    second_reg = register(client, event_id, second)
    third_reg = register(client, event_id, third, wait=True)
    assert client.patch(f"/api/events/{event_id}/reconfirmation/me", json={"intent": "attending"}, headers=first).status_code == 200
    assert client.patch(f"/api/events/{event_id}/reconfirmation/me", json={"intent": "not_attending"}, headers=second).status_code == 200
    assert client.post(f"/api/events/{event_id}/checkins", json={"participant_id": first_id}, headers=owner).status_code == 200
    roster = client.get(f"/api/events/{event_id}/participants", headers=owner)
    assert roster.status_code == 200, roster.text
    rows = roster.json()["items"]
    assert [x["registration_id"] for x in rows] == [first_reg, second_reg, third_reg]
    assert [x["full_name"] for x in rows] == ["First Guest", "Second Guest", None]
    assert [x["status"] for x in rows] == ["confirmed", "confirmed", "waitlisted"]
    assert rows[0]["checked_in_at"].endswith("Z")
    assert rows[1]["checked_in_at"] is None
    assert rows[1]["reconfirmation_intent"] == "not_attending"
    assert "example.com" not in roster.text
    summary = client.get(f"/api/events/{event_id}/participation-summary", headers=owner)
    assert summary.status_code == 200, summary.text
    assert summary.json() == {
        "event_id": event_id, "capacity": 2, "confirmed": 2, "waitlisted": 1,
        "cancelled": 0, "pending_offers": 0, "checked_in": 1,
        "reconfirmed_attending": 1, "reconfirmed_not_attending": 1,
        "reconfirmed_unsure": 0, "reconfirmation_unanswered": 0,
    }
    for h in (foreign, first, third):
        response = client.get(f"/api/events/{event_id}/participants", headers=h)
        assert response.status_code == 403
        assert client.get(f"/api/events/{event_id}/participation-summary", headers=h).status_code == 403
    assert client.get("/api/events/999999/participants", headers=owner).status_code == 404
    assert client.get(f"/api/events/{event_id}/participants").status_code == 401
    assert client.get(f"/api/events/{event_id}/participation-summary").status_code == 401


def test_dashboard_scoped_to_own_events_and_status(api):
    client, _ = api
    owner_id, owner = signup(client, "owner", "organizer")
    _, other = signup(client, "other", "organizer")
    _, guest = signup(client, "guest")
    _, waiting = signup(client, "waiting")
    assert client.get("/api/organizer/dashboard", headers=owner).json() == {
        "event_count": 0, "draft_events": 0, "published_events": 0,
        "cancelled_events": 0, "confirmed_registrations": 0,
        "waitlisted_registrations": 0, "checked_in": 0,
    }
    event(client, owner, publish=False)
    event_id = event(client, owner, capacity=1)
    event(client, other, title="Others")
    register(client, event_id, guest)
    register(client, event_id, waiting, wait=True)
    data = client.get("/api/organizer/dashboard", headers=owner).json()
    assert data == {"event_count": 2, "draft_events": 1, "published_events": 1,
        "cancelled_events": 0, "confirmed_registrations": 1,
        "waitlisted_registrations": 1, "checked_in": 0}
    assert client.get("/api/organizer/dashboard", headers=guest).status_code == 403
    assert client.get("/api/organizer/dashboard").status_code == 401


def test_summary_updates_after_cancellation_and_keeps_old_history(api):
    client, _ = api
    _, owner = signup(client, "owner", "organizer")
    _, guest = signup(client, "guest")
    event_id = event(client, owner)
    register(client, event_id, guest)
    assert client.post(f"/api/events/{event_id}/cancel", headers=owner,
        json={"reason": "No longer happening"}).status_code == 200
    summary = client.get(f"/api/events/{event_id}/participation-summary", headers=owner).json()
    assert summary["confirmed"] == 0
    assert summary["cancelled"] == 1
    assert summary["checked_in"] == 0
    assert client.get("/api/registrations/me", headers=guest).json()["items"][0]["event_status"] == "cancelled"


def test_batch_b_openapi_security_and_names(api):
    paths = api[0].get("/openapi.json").json()["paths"]
    for path, method in (
        ("/api/users/me", "get"), ("/api/users/me", "patch"),
        ("/api/registrations/me", "get"), ("/api/registrations/me/{registration_id}", "get"),
        ("/api/organizer/events", "get"), ("/api/organizer/events/{event_id}", "get"),
        ("/api/organizer/dashboard", "get"),
        ("/api/events/{event_id}/participants", "get"),
        ("/api/events/{event_id}/participation-summary", "get"),
    ):
        assert paths[path][method]["security"] == [{"bearerAuth": []}]
        assert "401" in paths[path][method]["responses"]
    openapi = api[0].get("/openapi.json").json()
    schema_ref = paths["/api/auth/register"]["post"]["requestBody"]["content"]["application/json"]["schema"]["$ref"]
    signup_schema = openapi["components"]["schemas"][schema_ref.rsplit("/", 1)[-1]]
    assert "full_name" in signup_schema["properties"]


def test_non_owner_roster_not_reachable_from_public_partner_api(api, monkeypatch):
    client, _ = api
    _, owner = signup(client, "owner", "organizer")
    _, guest = signup(client, "guest", name="Protected Name")
    event_id = event(client, owner)
    register(client, event_id, guest)
    assert "Protected Name" not in client.get(f"/api/events/{event_id}").text
    assert "Protected Name" not in client.get("/api/events").text
    monkeypatch.setenv("LOCALLOOP_PARTNER_AERIVA_API_KEY", "secure-test-key-that-is-over-32-bytes")
    partner = client.get(f"/api/public/events/{event_id}", headers={
        "X-API-Key": "secure-test-key-that-is-over-32-bytes"
    })
    assert partner.status_code == 200
    assert "Protected Name" not in partner.text
