from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.application.checkins import (
    CheckInForbidden,
    CheckInUnavailable,
    check_in_participant,
)
from app.application.reconfirmations import respond_to_reconfirmation
from app.application.registrations import (
    EventNotFound,
    cancel_registration,
    register_participant,
)
from app.domain.models import AttendanceRecord, Base, Event, Registration
from app.infrastructure.database import create_session_factory, create_sqlite_engine


@pytest.fixture
def sessions(tmp_path: Path) -> Iterator[sessionmaker[Session]]:
    engine = create_sqlite_engine(tmp_path / "localloop.sqlite3")
    Base.metadata.create_all(engine)
    try:
        yield create_session_factory(engine)
    finally:
        engine.dispose()


def create_event(
    sessions: sessionmaker[Session],
    *,
    organizer_id: str | None = "organizer-a",
    status: str = "published",
    waitlist_enabled: bool = False,
    capacity: int = 1,
) -> int:
    with sessions.begin() as session:
        event = Event(
            title="Community Workshop",
            organizer_id=organizer_id,
            status=status,
            waitlist_enabled=waitlist_enabled,
            capacity=capacity,
        )
        session.add(event)
        session.flush()
        return event.id


def attendance_records(sessions: sessionmaker[Session]) -> list[AttendanceRecord]:
    with sessions() as session:
        return list(session.scalars(select(AttendanceRecord).order_by(AttendanceRecord.id)))


def test_organizer_checks_in_confirmed_participant(
    sessions: sessionmaker[Session],
) -> None:
    event_id = create_event(sessions)
    registration_id = register_participant(sessions, event_id, "participant-a")
    timestamp = datetime(2026, 11, 25, 9, tzinfo=UTC)

    assert check_in_participant(
        sessions, event_id, "participant-a", "organizer-a", now=timestamp
    ) is True

    record = attendance_records(sessions)[0]
    assert record.event_id == event_id
    assert record.registration_id == registration_id
    assert record.participant_id == "participant-a"
    assert record.checked_in_by == "organizer-a"
    assert record.checked_in_at == timestamp.replace(tzinfo=None)


def test_checkin_without_reconfirmation_is_allowed(
    sessions: sessionmaker[Session],
) -> None:
    event_id = create_event(sessions)
    register_participant(sessions, event_id, "participant-a")

    assert check_in_participant(sessions, event_id, "participant-a", "organizer-a")


def test_not_attending_reconfirmation_does_not_block_checkin(
    sessions: sessionmaker[Session],
) -> None:
    event_id = create_event(sessions)
    register_participant(sessions, event_id, "participant-a")
    respond_to_reconfirmation(sessions, event_id, "participant-a", "not_attending")

    assert check_in_participant(sessions, event_id, "participant-a", "organizer-a")
    assert len(attendance_records(sessions)) == 1


def test_duplicate_checkin_is_idempotent(sessions: sessionmaker[Session]) -> None:
    event_id = create_event(sessions)
    register_participant(sessions, event_id, "participant-a")
    first = datetime(2026, 11, 25, 9, tzinfo=UTC)

    assert check_in_participant(sessions, event_id, "participant-a", "organizer-a", now=first)
    assert check_in_participant(
        sessions, event_id, "participant-a", "organizer-a", now=first + timedelta(hours=1)
    ) is False

    assert len(attendance_records(sessions)) == 1
    assert attendance_records(sessions)[0].checked_in_at == first.replace(tzinfo=None)


def test_non_organizer_cannot_checkin(sessions: sessionmaker[Session]) -> None:
    event_id = create_event(sessions)
    register_participant(sessions, event_id, "participant-a")

    with pytest.raises(CheckInForbidden):
        check_in_participant(sessions, event_id, "participant-a", "organizer-b")
    assert attendance_records(sessions) == []


def test_unassigned_event_cannot_be_checked_in(
    sessions: sessionmaker[Session],
) -> None:
    event_id = create_event(sessions, organizer_id=None)
    register_participant(sessions, event_id, "participant-a")

    with pytest.raises(CheckInForbidden):
        check_in_participant(sessions, event_id, "participant-a", "organizer-a")


@pytest.mark.parametrize("status", ["draft", "cancelled"])
def test_non_published_event_rejects_checkin(
    sessions: sessionmaker[Session], status: str
) -> None:
    event_id = create_event(sessions, status=status)
    with sessions.begin() as session:
        session.add(Registration(event_id=event_id, participant_id="participant-a"))

    with pytest.raises(CheckInUnavailable):
        check_in_participant(sessions, event_id, "participant-a", "organizer-a")
    assert attendance_records(sessions) == []


def test_missing_event_rejects_checkin(sessions: sessionmaker[Session]) -> None:
    with pytest.raises(EventNotFound):
        check_in_participant(sessions, 999, "participant-a", "organizer-a")


def test_unregistered_participant_cannot_checkin(
    sessions: sessionmaker[Session],
) -> None:
    event_id = create_event(sessions)
    with pytest.raises(CheckInUnavailable):
        check_in_participant(sessions, event_id, "participant-a", "organizer-a")


def test_waitlisted_participant_cannot_checkin(
    sessions: sessionmaker[Session],
) -> None:
    event_id = create_event(sessions, waitlist_enabled=True)
    register_participant(sessions, event_id, "participant-a")
    register_participant(sessions, event_id, "participant-b", join_waitlist=True)

    with pytest.raises(CheckInUnavailable):
        check_in_participant(sessions, event_id, "participant-b", "organizer-a")


def test_cancelled_participant_cannot_checkin(
    sessions: sessionmaker[Session],
) -> None:
    event_id = create_event(sessions)
    register_participant(sessions, event_id, "participant-a")
    cancel_registration(sessions, event_id, "participant-a")

    with pytest.raises(CheckInUnavailable):
        check_in_participant(sessions, event_id, "participant-a", "organizer-a")


@pytest.mark.parametrize(
    ("participant_id", "organizer_id"),
    [("", "organizer-a"), ("participant-a", "  ")],
)
def test_blank_actor_identifiers_rejected(
    sessions: sessionmaker[Session], participant_id: str, organizer_id: str
) -> None:
    event_id = create_event(sessions)
    with pytest.raises(ValueError):
        check_in_participant(sessions, event_id, participant_id, organizer_id)


def test_attendance_remains_unique_after_reregistration(
    sessions: sessionmaker[Session],
) -> None:
    event_id = create_event(sessions)
    first_id = register_participant(sessions, event_id, "participant-a")
    assert check_in_participant(sessions, event_id, "participant-a", "organizer-a")
    cancel_registration(sessions, event_id, "participant-a")
    second_id = register_participant(sessions, event_id, "participant-a")

    assert second_id != first_id
    assert check_in_participant(sessions, event_id, "participant-a", "organizer-a") is False
    assert attendance_records(sessions)[0].registration_id == first_id
    assert len(attendance_records(sessions)) == 1


def test_database_prevents_duplicate_event_participant_checkins(
    sessions: sessionmaker[Session],
) -> None:
    event_id = create_event(sessions)
    first_id = register_participant(sessions, event_id, "participant-a")
    assert check_in_participant(sessions, event_id, "participant-a", "organizer-a")
    cancel_registration(sessions, event_id, "participant-a")
    second_id = register_participant(sessions, event_id, "participant-a")

    with pytest.raises(IntegrityError):
        with sessions.begin() as session:
            session.add(
                AttendanceRecord(
                    event_id=event_id,
                    registration_id=second_id,
                    participant_id="participant-a",
                    checked_in_by="organizer-a",
                    checked_in_at=datetime(2026, 11, 25, 9),
                )
            )

    assert first_id != second_id


def test_concurrent_checkins_record_attendance_once(
    sessions: sessionmaker[Session],
) -> None:
    event_id = create_event(sessions)
    register_participant(sessions, event_id, "participant-a")

    with ThreadPoolExecutor(max_workers=2) as executor:
        outcomes = list(executor.map(
            lambda _: check_in_participant(
                sessions, event_id, "participant-a", "organizer-a"
            ),
            range(2),
        ))

    assert sorted(outcomes) == [False, True]
    with sessions() as session:
        assert session.scalar(select(func.count(AttendanceRecord.id))) == 1


def test_participant_can_checkin_to_different_events(
    sessions: sessionmaker[Session],
) -> None:
    first_event = create_event(sessions)
    second_event = create_event(sessions)
    register_participant(sessions, first_event, "participant-a")
    register_participant(sessions, second_event, "participant-a")

    assert check_in_participant(sessions, first_event, "participant-a", "organizer-a")
    assert check_in_participant(sessions, second_event, "participant-a", "organizer-a")
    assert len(attendance_records(sessions)) == 2
