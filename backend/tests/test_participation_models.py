from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.domain.models import Base, Event, Registration, RegistrationStatus
from app.infrastructure.database import create_session_factory, create_sqlite_engine


@pytest.fixture
def sessions(tmp_path: Path) -> Iterator[sessionmaker[Session]]:
    engine = create_sqlite_engine(tmp_path / "localloop.sqlite3")
    Base.metadata.create_all(engine)

    try:
        yield create_session_factory(engine)
    finally:
        engine.dispose()


def test_event_capacity_must_be_positive(sessions: sessionmaker[Session]) -> None:
    with pytest.raises(IntegrityError):
        with sessions.begin() as session:
            session.add(Event(title="Workshop", capacity=0))


@pytest.mark.parametrize("status", ["confirmed", "waitlisted"])
def test_participant_cannot_register_twice_while_active(
    sessions: sessionmaker[Session], status: str
) -> None:
    with sessions.begin() as session:
        event = Event(title="Workshop", capacity=2)
        session.add(event)
        session.flush()
        event_id = event.id
        session.add(Registration(event_id=event_id, participant_id="participant-a"))

    with pytest.raises(IntegrityError):
        with sessions.begin() as session:
            session.add(
                Registration(
                    event_id=event_id,
                    participant_id="participant-a",
                    status=status,
                )
            )


def test_cancelled_registration_allows_reregistration(
    sessions: sessionmaker[Session],
) -> None:
    with sessions.begin() as session:
        event = Event(title="Workshop", capacity=1)
        session.add(event)
        session.flush()
        event_id = event.id
        session.add(
            Registration(
                event_id=event_id,
                participant_id="participant-a",
                status=RegistrationStatus.CANCELLED.value,
            )
        )
        session.add(Registration(event_id=event_id, participant_id="participant-a"))

    with sessions() as session:
        assert session.query(Registration).count() == 2


def test_registration_requires_existing_event(sessions: sessionmaker[Session]) -> None:
    with pytest.raises(IntegrityError):
        with sessions.begin() as session:
            session.add(Registration(event_id=999, participant_id="participant-a"))
