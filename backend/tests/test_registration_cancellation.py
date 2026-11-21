from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.application.registrations import (
    EventNotFound,
    RegistrationNotFound,
    cancel_registration,
    register_participant,
)
from app.domain.models import Base, Event, EventStatus, Registration, RegistrationStatus
from app.infrastructure.database import create_session_factory, create_sqlite_engine


@pytest.fixture
def sessions(tmp_path: Path) -> Iterator[sessionmaker[Session]]:
    engine = create_sqlite_engine(tmp_path / "localloop.sqlite3")
    Base.metadata.create_all(engine)
    try:
        yield create_session_factory(engine)
    finally:
        engine.dispose()


def create_event(sessions: sessionmaker[Session], status: str = "published") -> int:
    with sessions.begin() as session:
        event = Event(title="Community Workshop", capacity=1, status=status)
        session.add(event)
        session.flush()
        return event.id


def test_cancelling_confirmed_registration_releases_capacity(
    sessions: sessionmaker[Session],
) -> None:
    event_id = create_event(sessions)
    registration_id = register_participant(sessions, event_id, "participant-a")

    assert cancel_registration(sessions, event_id, "participant-a") is True
    next_id = register_participant(sessions, event_id, "participant-b")

    with sessions() as session:
        assert session.get(Registration, registration_id).status == "cancelled"
        assert session.get(Registration, next_id).status == "confirmed"


def test_cancelling_waitlisted_registration_preserves_history(
    sessions: sessionmaker[Session],
) -> None:
    event_id = create_event(sessions)
    with sessions.begin() as session:
        registration = Registration(
            event_id=event_id,
            participant_id="participant-a",
            status=RegistrationStatus.WAITLISTED.value,
        )
        session.add(registration)
        session.flush()
        registration_id = registration.id

    assert cancel_registration(sessions, event_id, "participant-a") is True

    with sessions() as session:
        assert session.get(Registration, registration_id).status == "cancelled"


def test_repeated_cancellation_is_idempotent(sessions: sessionmaker[Session]) -> None:
    event_id = create_event(sessions)
    register_participant(sessions, event_id, "participant-a")

    assert cancel_registration(sessions, event_id, "participant-a") is True
    assert cancel_registration(sessions, event_id, "participant-a") is False

    with sessions() as session:
        assert session.scalar(select(func.count(Registration.id))) == 1


def test_cancellation_does_not_affect_other_participants(
    sessions: sessionmaker[Session],
) -> None:
    event_id = create_event(sessions)
    with sessions.begin() as session:
        session.add(Registration(event_id=event_id, participant_id="participant-a"))
        session.add(
            Registration(event_id=event_id, participant_id="participant-b", status="waitlisted")
        )

    assert cancel_registration(sessions, event_id, "participant-a") is True

    with sessions() as session:
        assert session.scalar(
            select(Registration.status).where(
                Registration.event_id == event_id,
                Registration.participant_id == "participant-b",
            )
        ) == "waitlisted"


def test_previous_cancellation_does_not_hide_active_registration(
    sessions: sessionmaker[Session],
) -> None:
    event_id = create_event(sessions)
    first_id = register_participant(sessions, event_id, "participant-a")
    assert cancel_registration(sessions, event_id, "participant-a") is True

    second_id = register_participant(sessions, event_id, "participant-a")
    assert cancel_registration(sessions, event_id, "participant-a") is True

    with sessions() as session:
        assert first_id != second_id
        assert session.get(Registration, first_id).status == "cancelled"
        assert session.get(Registration, second_id).status == "cancelled"


def test_missing_registration_is_rejected(sessions: sessionmaker[Session]) -> None:
    event_id = create_event(sessions)

    with pytest.raises(RegistrationNotFound):
        cancel_registration(sessions, event_id, "participant-a")


def test_missing_event_is_rejected(sessions: sessionmaker[Session]) -> None:
    with pytest.raises(EventNotFound):
        cancel_registration(sessions, 999, "participant-a")


def test_blank_participant_is_rejected(sessions: sessionmaker[Session]) -> None:
    event_id = create_event(sessions)

    with pytest.raises(ValueError):
        cancel_registration(sessions, event_id, "  ")


def test_cancellation_allowed_after_event_is_cancelled(
    sessions: sessionmaker[Session],
) -> None:
    event_id = create_event(sessions, status=EventStatus.CANCELLED.value)
    with sessions.begin() as session:
        session.add(Registration(event_id=event_id, participant_id="participant-a"))

    assert cancel_registration(sessions, event_id, "participant-a") is True


def test_concurrent_cancellations_only_change_status_once(
    sessions: sessionmaker[Session],
) -> None:
    event_id = create_event(sessions)
    register_participant(sessions, event_id, "participant-a")

    with ThreadPoolExecutor(max_workers=2) as executor:
        outcomes = list(
            executor.map(
                lambda _: cancel_registration(sessions, event_id, "participant-a"),
                range(2),
            )
        )

    assert sorted(outcomes) == [False, True]
    with sessions() as session:
        assert session.scalar(select(func.count(Registration.id))) == 1
        assert session.scalar(select(Registration.status)) == "cancelled"
