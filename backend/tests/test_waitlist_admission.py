from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.application.registrations import (
    DuplicateRegistration,
    EventFull,
    RegistrationClosed,
    cancel_registration,
    register_participant,
)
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


def create_event(
    sessions: sessionmaker[Session],
    *,
    capacity: int = 1,
    waitlist_enabled: bool = True,
    status: str = "published",
) -> int:
    with sessions.begin() as session:
        event = Event(
            title="Community Workshop",
            capacity=capacity,
            waitlist_enabled=waitlist_enabled,
            status=status,
        )
        session.add(event)
        session.flush()
        return event.id


def status_for(sessions: sessionmaker[Session], registration_id: int) -> str:
    with sessions() as session:
        registration = session.get(Registration, registration_id)
        assert registration is not None
        return registration.status


def test_first_participant_gets_seat_even_when_waitlist_requested(
    sessions: sessionmaker[Session],
) -> None:
    event_id = create_event(sessions)

    registration_id = register_participant(
        sessions, event_id, "participant-a", join_waitlist=True
    )

    assert status_for(sessions, registration_id) == RegistrationStatus.CONFIRMED.value


def test_full_event_allows_opted_in_waitlist(sessions: sessionmaker[Session]) -> None:
    event_id = create_event(sessions)
    register_participant(sessions, event_id, "participant-a")

    registration_id = register_participant(
        sessions, event_id, "participant-b", join_waitlist=True
    )

    assert status_for(sessions, registration_id) == RegistrationStatus.WAITLISTED.value


def test_full_event_requires_explicit_opt_in(sessions: sessionmaker[Session]) -> None:
    event_id = create_event(sessions)
    register_participant(sessions, event_id, "participant-a")

    with pytest.raises(EventFull):
        register_participant(sessions, event_id, "participant-b")


def test_waitlist_disabled_rejects_opted_in_request(
    sessions: sessionmaker[Session],
) -> None:
    event_id = create_event(sessions, waitlist_enabled=False)
    register_participant(sessions, event_id, "participant-a")

    with pytest.raises(EventFull):
        register_participant(sessions, event_id, "participant-b", join_waitlist=True)


def test_waitlisted_participant_cannot_duplicate_registration(
    sessions: sessionmaker[Session],
) -> None:
    event_id = create_event(sessions)
    register_participant(sessions, event_id, "participant-a")
    register_participant(sessions, event_id, "participant-b", join_waitlist=True)

    with pytest.raises(DuplicateRegistration):
        register_participant(sessions, event_id, "participant-b", join_waitlist=True)


def test_cancelled_seat_cannot_be_taken_ahead_of_existing_waitlist(
    sessions: sessionmaker[Session],
) -> None:
    event_id = create_event(sessions)
    register_participant(sessions, event_id, "participant-a")
    waiting_id = register_participant(
        sessions, event_id, "participant-b", join_waitlist=True
    )
    assert cancel_registration(sessions, event_id, "participant-a")

    with pytest.raises(EventFull):
        register_participant(sessions, event_id, "participant-c")

    next_waiting_id = register_participant(
        sessions, event_id, "participant-c", join_waitlist=True
    )
    assert status_for(sessions, waiting_id) == RegistrationStatus.WAITLISTED.value
    assert status_for(sessions, next_waiting_id) == RegistrationStatus.WAITLISTED.value


def test_waitlist_order_is_stable_by_registration_id(
    sessions: sessionmaker[Session],
) -> None:
    event_id = create_event(sessions)
    register_participant(sessions, event_id, "participant-a")
    registration_ids = [
        register_participant(sessions, event_id, name, join_waitlist=True)
        for name in ("participant-b", "participant-c", "participant-d")
    ]

    with sessions() as session:
        queued_ids = session.scalars(
            select(Registration.id)
            .where(
                Registration.event_id == event_id,
                Registration.status == RegistrationStatus.WAITLISTED.value,
            )
            .order_by(Registration.id)
        ).all()

    assert queued_ids == registration_ids


def test_cancelled_waitlist_entry_rejoins_at_tail(
    sessions: sessionmaker[Session],
) -> None:
    event_id = create_event(sessions)
    register_participant(sessions, event_id, "participant-a")
    register_participant(sessions, event_id, "participant-b", join_waitlist=True)
    registration_c = register_participant(
        sessions, event_id, "participant-c", join_waitlist=True
    )

    assert cancel_registration(sessions, event_id, "participant-b")
    registration_b = register_participant(
        sessions, event_id, "participant-b", join_waitlist=True
    )

    assert registration_b > registration_c
    with sessions() as session:
        queue = session.scalars(
            select(Registration.participant_id)
            .where(
                Registration.event_id == event_id,
                Registration.status == RegistrationStatus.WAITLISTED.value,
            )
            .order_by(Registration.id)
        ).all()
    assert queue == ["participant-c", "participant-b"]


def test_draft_event_cannot_accept_waitlist(sessions: sessionmaker[Session]) -> None:
    event_id = create_event(sessions, status="draft")

    with pytest.raises(RegistrationClosed):
        register_participant(sessions, event_id, "participant-a", join_waitlist=True)


def test_waitlist_entries_do_not_consume_confirmed_capacity(
    sessions: sessionmaker[Session],
) -> None:
    event_id = create_event(sessions)
    register_participant(sessions, event_id, "participant-a")
    register_participant(sessions, event_id, "participant-b", join_waitlist=True)
    register_participant(sessions, event_id, "participant-c", join_waitlist=True)

    with sessions() as session:
        confirmed_count = session.scalar(
            select(func.count(Registration.id)).where(
                Registration.event_id == event_id,
                Registration.status == RegistrationStatus.CONFIRMED.value,
            )
        )
    assert confirmed_count == 1


def test_concurrent_waitlist_admission_never_overbooks(
    sessions: sessionmaker[Session],
) -> None:
    event_id = create_event(sessions, capacity=2)

    def attempt(number: int) -> int:
        return register_participant(
            sessions, event_id, f"participant-{number}", join_waitlist=True
        )

    with ThreadPoolExecutor(max_workers=6) as executor:
        registration_ids = list(executor.map(attempt, range(8)))

    with sessions() as session:
        registrations = session.scalars(
            select(Registration).where(Registration.id.in_(registration_ids))
        ).all()
        statuses = [registration.status for registration in registrations]

    assert statuses.count(RegistrationStatus.CONFIRMED.value) == 2
    assert statuses.count(RegistrationStatus.WAITLISTED.value) == 6
