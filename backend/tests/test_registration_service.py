from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.application.registrations import (
    DuplicateRegistration,
    EventFull,
    EventNotFound,
    RegistrationClosed,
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


def create_event(
    sessions: sessionmaker[Session], capacity: int = 2, status: str = "published"
) -> int:
    with sessions.begin() as session:
        event = Event(title="Community Workshop", capacity=capacity, status=status)
        session.add(event)
        session.flush()
        return event.id


def test_registration_confirms_a_participant(sessions: sessionmaker[Session]) -> None:
    event_id = create_event(sessions)

    registration_id = register_participant(sessions, event_id, "participant-a")

    with sessions() as session:
        registration = session.get(Registration, registration_id)
        assert registration is not None
        assert registration.event_id == event_id
        assert registration.participant_id == "participant-a"
        assert registration.status == RegistrationStatus.CONFIRMED.value


def test_missing_event_is_rejected(sessions: sessionmaker[Session]) -> None:
    with pytest.raises(EventNotFound):
        register_participant(sessions, 999, "participant-a")


@pytest.mark.parametrize("status", [EventStatus.DRAFT.value, EventStatus.CANCELLED.value])
def test_unpublished_event_is_rejected(
    sessions: sessionmaker[Session], status: str
) -> None:
    event_id = create_event(sessions, status=status)

    with pytest.raises(RegistrationClosed):
        register_participant(sessions, event_id, "participant-a")


@pytest.mark.parametrize(
    "status", [RegistrationStatus.CONFIRMED.value, RegistrationStatus.WAITLISTED.value]
)
def test_active_registration_is_not_duplicated(
    sessions: sessionmaker[Session], status: str
) -> None:
    event_id = create_event(sessions)
    with sessions.begin() as session:
        session.add(
            Registration(event_id=event_id, participant_id="participant-a", status=status)
        )

    with pytest.raises(DuplicateRegistration):
        register_participant(sessions, event_id, "participant-a")


def test_full_event_rejects_another_registration(sessions: sessionmaker[Session]) -> None:
    event_id = create_event(sessions, capacity=1)
    register_participant(sessions, event_id, "participant-a")

    with pytest.raises(EventFull):
        register_participant(sessions, event_id, "participant-b")


def test_cancelled_registration_does_not_block_reregistration(
    sessions: sessionmaker[Session],
) -> None:
    event_id = create_event(sessions, capacity=1)
    with sessions.begin() as session:
        session.add(
            Registration(
                event_id=event_id,
                participant_id="participant-a",
                status=RegistrationStatus.CANCELLED.value,
            )
        )

    register_participant(sessions, event_id, "participant-a")

    with sessions() as session:
        assert session.scalar(select(func.count(Registration.id))) == 2


def test_waitlisted_participant_does_not_consume_confirmed_capacity(
    sessions: sessionmaker[Session],
) -> None:
    event_id = create_event(sessions, capacity=1)
    with sessions.begin() as session:
        session.add(
            Registration(
                event_id=event_id,
                participant_id="participant-a",
                status=RegistrationStatus.WAITLISTED.value,
            )
        )

    register_participant(sessions, event_id, "participant-b")

    with sessions() as session:
        assert session.scalar(
            select(func.count(Registration.id)).where(
                Registration.status == RegistrationStatus.CONFIRMED.value
            )
        ) == 1


def test_blank_participant_is_rejected(sessions: sessionmaker[Session]) -> None:
    event_id = create_event(sessions)

    with pytest.raises(ValueError):
        register_participant(sessions, event_id, "  ")


def test_concurrent_registrations_never_exceed_capacity(
    sessions: sessionmaker[Session],
) -> None:
    event_id = create_event(sessions, capacity=2)

    def attempt(participant_id: int) -> bool:
        try:
            register_participant(sessions, event_id, f"participant-{participant_id}")
            return True
        except EventFull:
            return False

    with ThreadPoolExecutor(max_workers=6) as executor:
        outcomes = list(executor.map(attempt, range(8)))

    assert outcomes.count(True) == 2
    assert outcomes.count(False) == 6
    with sessions() as session:
        assert session.scalar(
            select(func.count(Registration.id)).where(
                Registration.event_id == event_id,
                Registration.status == RegistrationStatus.CONFIRMED.value,
            )
        ) == 2
