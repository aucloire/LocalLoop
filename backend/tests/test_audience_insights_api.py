"""Batch C: consented interest answers and privacy-aware audience evidence."""
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.domain.models import (
    AttendanceRecord, Event, InterestQuestion, InterestResponse, Registration, User,
)
from app.infrastructure.auth import Principal, UserRole, issue_access_token
from app.infrastructure.database import create_sqlite_engine
from app.infrastructure.migrations import CURRENT_SCHEMA_VERSION, migrate_database, check_database_ready
from app.main import app

SECRET = "test-secret-for-audience-insights-with-40-characters"


@pytest.fixture
def api(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[TestClient, sessionmaker[Session]]]:
    monkeypatch.setenv("LOCALLOOP_DATABASE_PATH", str(tmp_path / "audience.sqlite3"))
    monkeypatch.setenv("LOCALLOOP_JWT_SECRET", SECRET)
    with TestClient(app) as client:
        yield client, app.state.sessions


def account(sessions: sessionmaker[Session], handle: str, role: str = "participant") -> dict[str, str]:
    with sessions.begin() as session:
        session.add(User(id=handle, email=f"{handle}@example.com", role=role, password_hash="not-a-real-hash"))
    role_enum = UserRole.ORGANIZER if role == "organizer" else UserRole.PARTICIPANT
    return {"Authorization": "Bearer " + issue_access_token(Principal(handle, role_enum))}


def event(sessions: sessionmaker[Session], organizer: str = "owner", *, publish: bool = False,
          ends_at: datetime | None = None, capacity: int = 100) -> int:
    with sessions.begin() as session:
        start = (ends_at - timedelta(hours=3)) if ends_at is not None else datetime.now(UTC).replace(tzinfo=None) + timedelta(days=5)
        end = ends_at if ends_at is not None else start + timedelta(hours=2)
        obj = Event(title="Bandung Community", organizer_id=organizer, status="published" if publish else "draft",
                    capacity=capacity, waitlist_enabled=True, event_format="in_person", location="Bandung",
                    starts_at=start, ends_at=end)
        session.add(obj)
        session.flush()
        return obj.id


def create_question(client: TestClient, event_id: int, owner: dict, *, prompt: str = "What interests you?",
                    options: list[str] | None = None):
    return client.post(f"/api/events/{event_id}/interest-questions", headers=owner,
                       json={"prompt": prompt, "options": options or ["Art", "Sports"]})


def register(client: TestClient, event_id: int, participant: dict, qid: int | None = None,
             answer: str = "Art", **kwargs):
    data = {"interest_consent": qid is not None, "interest_answers": (
        [{"question_id": qid, "answer": answer}] if qid is not None else []
    )}
    data.update(kwargs)
    return client.post(f"/api/events/{event_id}/registrations", headers=participant, json=data)


def prepare(api, *, status="published"):
    client, sessions = api
    owner = account(sessions, "owner", "organizer")
    event_id = event(sessions, publish=False)
    q = create_question(client, event_id, owner)
    assert q.status_code == 201, q.text
    qid = q.json()["id"]
    if status == "published":
        with sessions.begin() as session:
            session.get(Event, event_id).status = "published"
    return client, sessions, owner, event_id, qid


def test_question_owner_and_publication_visibility(api):
    client, sessions, owner, event_id, qid = prepare(api, status="draft")
    other = account(sessions, "other", "organizer")
    participant = account(sessions, "person")
    path = f"/api/events/{event_id}/interest-questions"
    assert client.get(path).status_code == 404
    assert client.post(path, json={"prompt": "Another", "options": ["A", "B"]}).status_code == 401
    assert create_question(client, event_id, participant).status_code == 403
    assert create_question(client, event_id, other).status_code == 403
    assert client.get(f"/api/organizer/events/{event_id}/interest-questions", headers=other).status_code == 403
    assert client.get(f"/api/organizer/events/{event_id}/interest-questions", headers=owner).json()["items"][0]["id"] == qid
    with sessions.begin() as session:
        session.get(Event, event_id).status = "published"
    result = client.get(path)
    assert result.status_code == 200
    assert result.json() == {"items": [{"id": qid, "event_id": event_id,
                                        "prompt": "What interests you?", "options": ["Art", "Sports"]}]}
    assert create_question(client, event_id, owner).status_code == 409
    with sessions.begin() as session:
        session.get(Event, event_id).status = "cancelled"
    assert client.get(path).status_code == 404


def test_question_limits_options_and_duplicate_text(api):
    client, _, owner, event_id, _ = prepare(api, status="draft")
    assert create_question(client, event_id, owner).status_code == 409
    for value in (["A", "a"], ["  ", "Sports"], ["Only one"], ["a" * 81, "B"],
                  ["A", "B", "C", "D", "E", "F", "G"]):
        assert create_question(client, event_id, owner, prompt="Another?", options=value).status_code == 422
    assert create_question(client, event_id, owner, prompt="Second?").status_code == 201
    assert create_question(client, event_id, owner, prompt="Third?").status_code == 201
    assert create_question(client, event_id, owner, prompt="Fourth?").status_code == 409


def test_registration_requires_consent_and_valid_answers_atomically(api):
    client, sessions, owner, event_id, qid = prepare(api)
    participant = account(sessions, "person")
    assert register(client, event_id, participant, qid, interest_consent=False).status_code == 422
    assert register(client, event_id, participant, qid, answer="Not an option").status_code == 422
    assert register(client, event_id, participant, 987654).status_code == 422
    assert client.post(f"/api/events/{event_id}/registrations", headers=participant,
        json={"interest_consent": True, "interest_answers": [
            {"question_id": qid, "answer": "Art"}, {"question_id": qid, "answer": "Sports"}
        ]}).status_code == 422
    with sessions() as session:
        assert session.scalars(select(Registration)).all() == []
        assert session.scalars(select(InterestResponse)).all() == []
    registered = register(client, event_id, participant, qid)
    assert registered.status_code == 201, registered.text
    with sessions() as session:
        answers = session.scalars(select(InterestResponse)).all()
        assert len(answers) == 1
        assert answers[0].registration_id == registered.json()["id"]
        assert answers[0].answer == "Art" and answers[0].consented is True
    assert register(client, event_id, participant, qid).status_code == 409


def test_registration_without_interest_answers_is_backward_compatible(api):
    client, sessions, _, event_id, _ = prepare(api)
    guest = account(sessions, "guest")
    r = client.post(f"/api/events/{event_id}/registrations", headers=guest, json={})
    assert r.status_code == 201
    with sessions() as session:
        assert session.scalars(select(InterestResponse)).all() == []


def test_cross_event_question_id_cannot_be_reused(api):
    client, sessions, owner, event_id, qid = prepare(api)
    other_event = event(sessions, publish=True)
    guest = account(sessions, "guest")
    response = register(client, other_event, guest, qid)
    assert response.status_code == 422
    with sessions() as session:
        assert session.scalar(select(Registration.id).where(Registration.event_id == other_event)) is None


def test_small_group_suppression_prevents_differencing(api):
    client, sessions, owner, event_id, qid = prepare(api)
    url = f"/api/events/{event_id}/audience-summary"
    for i in range(4):
        assert register(client, event_id, account(sessions, f"art{i}"), qid).status_code == 201
    summary = client.get(url, headers=owner).json()
    dist = summary["interests"][0]
    assert dist == {"question_id": qid, "prompt": "What interests you?",
                    "suppressed": True, "respondents": None, "option_counts": None}
    assert summary["confirmed"] == 4
    assert summary["no_show"] is None and summary["attendance_rate_percent"] is None
    assert register(client, event_id, account(sessions, "art4"), qid).status_code == 201
    dist = client.get(url, headers=owner).json()["interests"][0]
    assert dist["suppressed"] is False and dist["option_counts"] == {"Art": 5, "Sports": 0}
    assert register(client, event_id, account(sessions, "sport0"), qid, answer="Sports").status_code == 201
    assert client.get(url, headers=owner).json()["interests"][0]["suppressed"] is True
    for i in range(1, 5):
        assert register(client, event_id, account(sessions, f"sport{i}"), qid, answer="Sports").status_code == 201
    summary = client.get(url, headers=owner).json()
    assert summary["interests"][0]["option_counts"] == {"Art": 5, "Sports": 5}
    assert summary["interests"][0]["respondents"] == 10
    assert summary["total_registrations"] == 10


def test_cancelled_answers_excluded_and_consent_revocable(api):
    client, sessions, owner, event_id, qid = prepare(api)
    records = []
    for i in range(5):
        auth = account(sessions, f"p{i}")
        response = register(client, event_id, auth, qid)
        assert response.status_code == 201
        records.append((auth, response.json()["id"]))
    url = f"/api/events/{event_id}/audience-evidence"
    assert client.get(url, headers=owner).json()["interests"][0]["respondents"] == 5
    auth0, r0 = records[0]
    assert client.delete(f"/api/registrations/me/{r0}/interest-answers", headers=records[1][0]).status_code == 404
    assert client.delete(f"/api/registrations/me/{r0}/interest-answers", headers=auth0).status_code == 204
    assert client.delete(f"/api/registrations/me/{r0}/interest-answers", headers=auth0).status_code == 204
    summary = client.get(url, headers=owner).json()
    assert summary["interests"][0]["suppressed"] is True
    with sessions() as session:
        assert session.scalar(select(InterestResponse.id).where(InterestResponse.registration_id == r0)) is None
    assert client.delete(f"/api/events/{event_id}/registrations/me", headers=records[1][0]).status_code == 204
    with sessions() as session:
        assert session.scalar(select(InterestResponse.id).where(
            InterestResponse.registration_id == records[1][1])) is not None
    assert client.get(url, headers=owner).json()["interests"][0]["suppressed"] is True
    assert client.delete(f"/api/registrations/me/{records[1][1]}/interest-answers",
                         headers=records[1][0]).status_code == 204


def test_attendance_rate_and_no_show_only_after_event_end(api):
    client, sessions, owner, event_id, qid = prepare(api)
    auth_a = account(sessions, "attender")
    auth_b = account(sessions, "absent")
    id_a = register(client, event_id, auth_a, qid).json()["id"]
    register(client, event_id, auth_b, qid)
    with sessions.begin() as session:
        now = datetime.now(UTC).replace(tzinfo=None)
        session.add(AttendanceRecord(event_id=event_id, registration_id=id_a, participant_id="attender",
                                     checked_in_by="owner", checked_in_at=now))
    summary = client.get(f"/api/events/{event_id}/audience-summary", headers=owner).json()
    assert summary["checked_in"] == 1
    assert summary["no_show"] is None
    with sessions.begin() as session:
        session.get(Event, event_id).ends_at = datetime.now(UTC).replace(tzinfo=None) - timedelta(minutes=1)
    done = client.get(f"/api/events/{event_id}/audience-summary", headers=owner).json()
    assert done["no_show"] == 1
    assert done["attendance_eligible"] == 2
    assert done["attendance_rate_percent"] == 50.0
    # A checked-in participant can cancel later; preserve actual attendance.
    assert client.delete(f"/api/events/{event_id}/registrations/me", headers=auth_a).status_code == 204
    after = client.get(f"/api/events/{event_id}/audience-summary", headers=owner).json()
    assert after["attendance_eligible"] == 2 and after["attendance_rate_percent"] == 50.0
    with sessions.begin() as session:
        session.get(Event, event_id).status = "cancelled"
    cancelled = client.get(f"/api/events/{event_id}/audience-summary", headers=owner).json()
    assert cancelled["no_show"] is None and cancelled["attendance_rate_percent"] is None


def test_evidence_is_owner_only_and_no_raw_personal_answers(api):
    client, sessions, owner, event_id, qid = prepare(api)
    outsider = account(sessions, "outsider", "organizer")
    guest = account(sessions, "privateguest")
    assert register(client, event_id, guest, qid).status_code == 201
    for endpoint in ("audience-summary", "audience-evidence"):
        url = f"/api/events/{event_id}/{endpoint}"
        assert client.get(url).status_code == 401
        assert client.get(url, headers=guest).status_code == 403
        assert client.get(url, headers=outsider).status_code == 403
        result = client.get(url, headers=owner)
        assert result.status_code == 200
        text = result.text
        assert "privateguest" not in text and "@example.com" not in text
        assert "registration_id" not in text and "consented" not in text
    assert client.get(f"/api/public/events/{event_id}").status_code in (401, 503)


def test_v4_to_v5_migration_keeps_existing_users_and_events(tmp_path: Path):
    database = tmp_path / "upgrade.sqlite3"
    engine = create_sqlite_engine(database)
    try:
        assert migrate_database(engine)
        assert CURRENT_SCHEMA_VERSION == 5
        with engine.begin() as conn:
            conn.exec_driver_sql("INSERT INTO events (id,title,capacity,status,waitlist_enabled) VALUES (42,'Legacy event',5,'published',0)")
            conn.exec_driver_sql("INSERT INTO users (id,email,password_hash,role) VALUES ('legacy','legacy@example.com','hash','participant')")
            conn.exec_driver_sql("DELETE FROM schema_migrations WHERE version=5")
            conn.exec_driver_sql("DROP TABLE interest_responses")
            conn.exec_driver_sql("DROP TABLE interest_questions")
        assert migrate_database(engine) is True
        check_database_ready(engine)
        with engine.connect() as conn:
            assert conn.exec_driver_sql("SELECT title FROM events WHERE id=42").scalar() == "Legacy event"
            assert conn.exec_driver_sql("SELECT email FROM users WHERE id='legacy'").scalar() == "legacy@example.com"
            assert conn.exec_driver_sql("SELECT version FROM schema_migrations ORDER BY version").fetchall() == [
                (1,), (2,), (3,), (4,), (5,)
            ]
        assert migrate_database(engine) is False
    finally:
        engine.dispose()
