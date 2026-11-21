from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.application.events import (
    EventForbidden,
    EventNotFound,
    EventNotPublishable,
    create_event_draft,
    publish_event,
)
from app.domain.models import Base, Event, EventFormat, EventStatus
from app.infrastructure.database import create_session_factory, create_sqlite_engine
from app.main import app


@pytest.fixture
def sessions(tmp_path: Path) -> Iterator[sessionmaker[Session]]:
    engine = create_sqlite_engine(tmp_path / "localloop.sqlite3")
    Base.metadata.create_all(engine)
    try:
        yield create_session_factory(engine)
    finally:
        engine.dispose()


def create_ready_draft(
    sessions: sessionmaker[Session],
    *,
    event_format: EventFormat = EventFormat.IN_PERSON,
    location: str | None = "Community Hall",
    starts_at: datetime | None = None,
    ends_at: datetime | None = None,
) -> int:
    start = starts_at or datetime(2026, 12, 1, 9, tzinfo=UTC)
    return create_event_draft(
        sessions,
        organizer_id="organizer-a",
        title="Local Workshop",
        capacity=2,
        waitlist_enabled=True,
        event_format=event_format,
        starts_at=start,
        ends_at=ends_at or start + timedelta(hours=2),
        location=location,
    )


def test_created_draft_is_not_published(sessions: sessionmaker[Session]) -> None:
    event_id = create_ready_draft(sessions)
    with sessions() as session:
        event = session.get(Event, event_id)
        assert event is not None
        assert event.organizer_id == "organizer-a"
        assert event.status == EventStatus.DRAFT.value
        assert event.waitlist_enabled is True
        assert event.event_format == EventFormat.IN_PERSON.value
        assert event.location == "Community Hall"


def test_incomplete_draft_can_be_saved_but_not_published(
    sessions: sessionmaker[Session],
) -> None:
    event_id = create_event_draft(
        sessions, organizer_id="organizer-a", title="Workshop", capacity=12
    )

    with pytest.raises(EventNotPublishable):
        publish_event(sessions, event_id, "organizer-a")
    with sessions() as session:
        assert session.get(Event, event_id).status == EventStatus.DRAFT.value


def test_organizer_publishes_complete_in_person_event(
    sessions: sessionmaker[Session],
) -> None:
    event_id = create_ready_draft(sessions)
    assert publish_event(sessions, event_id, "organizer-a") is True
    with sessions() as session:
        assert session.get(Event, event_id).status == EventStatus.PUBLISHED.value


def test_online_event_does_not_require_location(sessions: sessionmaker[Session]) -> None:
    event_id = create_ready_draft(
        sessions, event_format=EventFormat.ONLINE, location=None
    )
    assert publish_event(sessions, event_id, "organizer-a") is True


def test_in_person_event_requires_location(sessions: sessionmaker[Session]) -> None:
    event_id = create_ready_draft(sessions, location="  ")
    with pytest.raises(EventNotPublishable, match="location"):
        publish_event(sessions, event_id, "organizer-a")


@pytest.mark.parametrize("missing", ["starts_at", "ends_at"])
def test_publication_requires_both_schedule_fields(
    sessions: sessionmaker[Session], missing: str
) -> None:
    start = datetime(2026, 12, 1, 9, tzinfo=UTC)
    event_id = create_event_draft(
        sessions,
        organizer_id="organizer-a",
        title="Workshop",
        capacity=2,
        event_format="online",
        starts_at=None if missing == "starts_at" else start,
        ends_at=None if missing == "ends_at" else start + timedelta(hours=2),
    )
    with pytest.raises(EventNotPublishable):
        publish_event(sessions, event_id, "organizer-a")


@pytest.mark.parametrize("end_offset", [0, -1])
def test_publication_rejects_non_positive_duration(
    sessions: sessionmaker[Session], end_offset: int
) -> None:
    start = datetime(2026, 12, 1, 9, tzinfo=UTC)
    event_id = create_ready_draft(
        sessions, starts_at=start, ends_at=start + timedelta(hours=end_offset)
    )
    with pytest.raises(EventNotPublishable, match="end after"):
        publish_event(sessions, event_id, "organizer-a")


def test_unknown_event_cannot_be_published(sessions: sessionmaker[Session]) -> None:
    with pytest.raises(EventNotFound):
        publish_event(sessions, 999, "organizer-a")


def test_another_organizer_cannot_publish(sessions: sessionmaker[Session]) -> None:
    event_id = create_ready_draft(sessions)
    with pytest.raises(EventForbidden):
        publish_event(sessions, event_id, "organizer-b")


def test_blank_organizer_cannot_publish(sessions: sessionmaker[Session]) -> None:
    event_id = create_ready_draft(sessions)
    with pytest.raises(ValueError):
        publish_event(sessions, event_id, " ")


@pytest.mark.parametrize(
    "overrides",
    [
        {"organizer_id": " "},
        {"title": " "},
        {"capacity": 0},
        {"capacity": -3},
        {"event_format": "hybrid"},
        {"title": "A" * 201},
        {"location": "L" * 241},
    ],
)
def test_invalid_draft_inputs_are_rejected(
    sessions: sessionmaker[Session], overrides: dict
) -> None:
    values = {"organizer_id": "organizer-a", "title": "Workshop", "capacity": 3}
    values.update(overrides)
    with pytest.raises(ValueError):
        create_event_draft(sessions, **values)


def test_publishing_already_published_event_is_idempotent(
    sessions: sessionmaker[Session],
) -> None:
    event_id = create_ready_draft(sessions)
    assert publish_event(sessions, event_id, "organizer-a") is True
    assert publish_event(sessions, event_id, "organizer-a") is False


def test_cancelled_event_cannot_be_republished(sessions: sessionmaker[Session]) -> None:
    event_id = create_ready_draft(sessions)
    with sessions.begin() as session:
        session.get(Event, event_id).status = EventStatus.CANCELLED.value
    with pytest.raises(EventNotPublishable):
        publish_event(sessions, event_id, "organizer-a")


def test_database_rejects_unknown_event_format(sessions: sessionmaker[Session]) -> None:
    with pytest.raises(IntegrityError):
        with sessions.begin() as session:
            session.add(Event(title="Invalid", capacity=1, event_format="hybrid"))


def test_aware_times_are_stored_in_utc(sessions: sessionmaker[Session]) -> None:
    local_start = datetime(2026, 12, 1, 16, tzinfo=timezone(timedelta(hours=7)))
    event_id = create_ready_draft(sessions, starts_at=local_start)
    with sessions() as session:
        event = session.get(Event, event_id)
        assert event.starts_at == datetime(2026, 12, 1, 9)
        assert event.ends_at == datetime(2026, 12, 1, 11)


def test_simultaneous_publication_only_changes_status_once(
    sessions: sessionmaker[Session],
) -> None:
    event_id = create_ready_draft(sessions)
    with ThreadPoolExecutor(max_workers=2) as executor:
        outcomes = list(
            executor.map(lambda _: publish_event(sessions, event_id, "organizer-a"), range(2))
        )
    assert sorted(outcomes) == [False, True]


def test_public_catalog_shows_event_only_after_publication(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("LOCALLOOP_DATABASE_PATH", str(tmp_path / "catalog.sqlite3"))
    with TestClient(app) as client:
        event_id = create_ready_draft(app.state.sessions)
        assert client.get(f"/api/events/{event_id}").status_code == 404
        assert client.get("/api/events").json() == {"items": []}

        assert publish_event(app.state.sessions, event_id, "organizer-a")
        assert client.get(f"/api/events/{event_id}").status_code == 200
        assert client.get("/api/events").json()["items"][0]["id"] == event_id
        assert client.post("/api/events", json={}).status_code == 405
        assert client.post(f"/api/events/{event_id}/publish").status_code == 404
