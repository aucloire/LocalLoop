from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.application.reconfirmations import (
    ReconfirmationUnavailable,
    respond_to_reconfirmation,
)
from app.application.waitlist_offers import issue_waitlist_offers
from app.application.registrations import (
    EventFull,
    EventNotFound,
    cancel_registration,
    register_participant,
)
from app.domain.models import (
    AttendanceIntent,
    Base,
    Event,
    Reconfirmation,
    Registration,
    RegistrationStatus,
)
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
    status: str = "published",
    capacity: int = 1,
    waitlist_enabled: bool = False,
) -> int:
    with sessions.begin() as session:
        event = Event(
            title="Community Workshop",
            status=status,
            capacity=capacity,
            waitlist_enabled=waitlist_enabled,
        )
        session.add(event)
        session.flush()
        return event.id


def responses(sessions: sessionmaker[Session]) -> list[Reconfirmation]:
    with sessions() as session:
        return list(session.scalars(select(Reconfirmation).order_by(Reconfirmation.id)))


def test_confirmed_participant_records_intention(sessions: sessionmaker[Session]) -> None:
    event_id = create_event(sessions)
    registration_id = register_participant(sessions, event_id, "participant-a")
    answered_at = datetime(2026, 11, 25, 9, 0, tzinfo=UTC)

    assert respond_to_reconfirmation(
        sessions, event_id, "participant-a", AttendanceIntent.ATTENDING,
        now=answered_at,
    ) is True

    saved = responses(sessions)
    assert len(saved) == 1
    assert saved[0].registration_id == registration_id
    assert saved[0].intent == AttendanceIntent.ATTENDING.value
    assert saved[0].responded_at == answered_at.replace(tzinfo=None)


def test_not_attending_response_preserves_registration_and_seat(
    sessions: sessionmaker[Session],
) -> None:
    event_id = create_event(sessions)
    registration_id = register_participant(sessions, event_id, "participant-a")

    respond_to_reconfirmation(sessions, event_id, "participant-a", "not_attending")

    with sessions() as session:
        assert session.get(Registration, registration_id).status == "confirmed"
    with pytest.raises(EventFull):
        register_participant(sessions, event_id, "participant-b")


def test_unanswered_reconfirmation_has_no_record_and_preserves_registration(
    sessions: sessionmaker[Session],
) -> None:
    event_id = create_event(sessions)
    registration_id = register_participant(sessions, event_id, "participant-a")

    assert responses(sessions) == []
    with sessions() as session:
        assert session.get(Registration, registration_id).status == "confirmed"


def test_repeated_response_is_idempotent(sessions: sessionmaker[Session]) -> None:
    event_id = create_event(sessions)
    register_participant(sessions, event_id, "participant-a")
    first = datetime(2026, 11, 25, 9, 0, tzinfo=UTC)

    assert respond_to_reconfirmation(
        sessions, event_id, "participant-a", "attending", now=first
    ) is True
    assert respond_to_reconfirmation(
        sessions, event_id, "participant-a", "attending", now=first + timedelta(hours=1)
    ) is False

    saved = responses(sessions)
    assert len(saved) == 1
    assert saved[0].responded_at == first.replace(tzinfo=None)


def test_changing_response_updates_existing_record(sessions: sessionmaker[Session]) -> None:
    event_id = create_event(sessions)
    register_participant(sessions, event_id, "participant-a")
    first = datetime(2026, 11, 25, 9, 0, tzinfo=UTC)
    changed = first + timedelta(hours=2)
    respond_to_reconfirmation(sessions, event_id, "participant-a", "attending", now=first)
    initial_id = responses(sessions)[0].id

    assert respond_to_reconfirmation(
        sessions, event_id, "participant-a", "unsure", now=changed
    ) is True

    saved = responses(sessions)
    assert len(saved) == 1
    assert saved[0].id == initial_id
    assert saved[0].intent == "unsure"
    assert saved[0].responded_at == changed.replace(tzinfo=None)


def test_cancellation_retains_reconfirmation_history(
    sessions: sessionmaker[Session],
) -> None:
    event_id = create_event(sessions)
    first_registration_id = register_participant(sessions, event_id, "participant-a")
    respond_to_reconfirmation(sessions, event_id, "participant-a", "attending")
    cancel_registration(sessions, event_id, "participant-a")

    second_registration_id = register_participant(sessions, event_id, "participant-a")
    respond_to_reconfirmation(sessions, event_id, "participant-a", "unsure")

    saved = responses(sessions)
    assert second_registration_id != first_registration_id
    assert len(saved) == 2
    assert [(item.registration_id, item.intent) for item in saved] == [
        (first_registration_id, "attending"),
        (second_registration_id, "unsure"),
    ]


def test_waitlisted_participant_cannot_reconfirm(sessions: sessionmaker[Session]) -> None:
    event_id = create_event(sessions, waitlist_enabled=True)
    register_participant(sessions, event_id, "participant-a")
    register_participant(sessions, event_id, "participant-b", join_waitlist=True)

    with pytest.raises(ReconfirmationUnavailable):
        respond_to_reconfirmation(sessions, event_id, "participant-b", "attending")
    assert responses(sessions) == []


def test_cancelled_participant_cannot_reconfirm(sessions: sessionmaker[Session]) -> None:
    event_id = create_event(sessions)
    register_participant(sessions, event_id, "participant-a")
    cancel_registration(sessions, event_id, "participant-a")

    with pytest.raises(ReconfirmationUnavailable):
        respond_to_reconfirmation(sessions, event_id, "participant-a", "attending")
    assert responses(sessions) == []


@pytest.mark.parametrize("status", ["draft", "cancelled"])
def test_unpublished_event_rejects_reconfirmation(
    sessions: sessionmaker[Session], status: str
) -> None:
    event_id = create_event(sessions, status=status)
    with sessions.begin() as session:
        session.add(Registration(event_id=event_id, participant_id="participant-a"))

    with pytest.raises(ReconfirmationUnavailable):
        respond_to_reconfirmation(sessions, event_id, "participant-a", "attending")


def test_missing_event_rejected(sessions: sessionmaker[Session]) -> None:
    with pytest.raises(EventNotFound):
        respond_to_reconfirmation(sessions, 999, "participant-a", "attending")


def test_participant_without_registration_rejected(
    sessions: sessionmaker[Session],
) -> None:
    event_id = create_event(sessions)
    with pytest.raises(ReconfirmationUnavailable):
        respond_to_reconfirmation(sessions, event_id, "participant-a", "attending")


def test_invalid_intent_rejected(sessions: sessionmaker[Session]) -> None:
    event_id = create_event(sessions)
    register_participant(sessions, event_id, "participant-a")
    with pytest.raises(ValueError):
        respond_to_reconfirmation(sessions, event_id, "participant-a", "maybe")
    assert responses(sessions) == []


def test_blank_participant_rejected(sessions: sessionmaker[Session]) -> None:
    event_id = create_event(sessions)
    with pytest.raises(ValueError):
        respond_to_reconfirmation(sessions, event_id, " ", "attending")


def test_database_disallows_duplicate_reconfirmations(
    sessions: sessionmaker[Session],
) -> None:
    event_id = create_event(sessions)
    registration_id = register_participant(sessions, event_id, "participant-a")
    with pytest.raises(IntegrityError):
        with sessions.begin() as session:
            at = datetime(2026, 11, 25, 9, 0)
            session.add_all([
                Reconfirmation(registration_id=registration_id, intent="attending", responded_at=at),
                Reconfirmation(registration_id=registration_id, intent="unsure", responded_at=at),
            ])


def test_concurrent_responses_do_not_create_duplicates(
    sessions: sessionmaker[Session],
) -> None:
    event_id = create_event(sessions)
    register_participant(sessions, event_id, "participant-a")

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(
            lambda _: respond_to_reconfirmation(
                sessions, event_id, "participant-a", "attending"
            ),
            range(2),
        ))

    assert sorted(results) == [False, True]
    assert len(responses(sessions)) == 1


def test_not_attending_response_does_not_advance_waitlist(
    sessions: sessionmaker[Session],
) -> None:
    event_id = create_event(sessions, waitlist_enabled=True)
    reg_id = register_participant(sessions, event_id, "participant-a")
    register_participant(sessions, event_id, "participant-b", join_waitlist=True)

    respond_to_reconfirmation(sessions, event_id, "participant-a", "not_attending")

    assert issue_waitlist_offers(sessions, event_id) == []
    with sessions() as session:
        assert session.get(Registration, reg_id).status == RegistrationStatus.CONFIRMED.value
        assert session.scalar(select(func.count(Reconfirmation.id))) == 1
