from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.application.registrations import (
    EventFull,
    cancel_registration,
    register_participant,
)
from app.application.waitlist_offers import (
    WaitlistEventNotFound,
    WaitlistOfferExpired,
    WaitlistOfferNotFound,
    WaitlistOfferUnavailable,
    accept_waitlist_offer,
    issue_waitlist_offers,
)
from app.domain.models import (
    Base,
    Event,
    Registration,
    RegistrationStatus,
    WaitlistOffer,
    WaitlistOfferStatus,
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


def create_event(sessions: sessionmaker[Session], capacity: int = 1) -> int:
    with sessions.begin() as session:
        event = Event(title="Community Workshop", capacity=capacity, status="published", waitlist_enabled=True)
        session.add(event)
        session.flush()
        return event.id


def setup_queue(sessions: sessionmaker[Session], *waiting: str, capacity: int = 1) -> tuple[int, dict[str, int]]:
    event_id = create_event(sessions, capacity)
    ids = {"participant-a": register_participant(sessions, event_id, "participant-a")}
    for participant in waiting:
        ids[participant] = register_participant(sessions, event_id, participant, join_waitlist=True)
    return event_id, ids


def get_offers(sessions: sessionmaker[Session], event_id: int) -> list[WaitlistOffer]:
    with sessions() as session:
        return session.scalars(
            select(WaitlistOffer)
            .join(Registration, WaitlistOffer.registration_id == Registration.id)
            .where(Registration.event_id == event_id)
            .order_by(WaitlistOffer.id)
        ).all()


def test_cancellation_offers_seat_to_first_waiting_participant(sessions: sessionmaker[Session]) -> None:
    event_id, ids = setup_queue(sessions, "participant-b", "participant-c")

    assert cancel_registration(sessions, event_id, "participant-a")

    offers = get_offers(sessions, event_id)
    assert len(offers) == 1
    assert offers[0].registration_id == ids["participant-b"]
    assert offers[0].status == WaitlistOfferStatus.PENDING.value
    with sessions() as session:
        assert session.get(Registration, ids["participant-b"]).status == "waitlisted"
        assert session.get(Registration, ids["participant-c"]).status == "waitlisted"


def test_accepting_offer_confirms_registration(sessions: sessionmaker[Session]) -> None:
    event_id, ids = setup_queue(sessions, "participant-b")
    cancel_registration(sessions, event_id, "participant-a")
    offer = get_offers(sessions, event_id)[0]

    assert accept_waitlist_offer(sessions, offer.id, "participant-b") is True
    assert accept_waitlist_offer(sessions, offer.id, "participant-b") is False

    with sessions() as session:
        assert session.get(Registration, ids["participant-b"]).status == "confirmed"
        assert session.get(WaitlistOffer, offer.id).status == "accepted"


def test_pending_offer_reserves_capacity(sessions: sessionmaker[Session]) -> None:
    event_id, _ = setup_queue(sessions, "participant-b")
    cancel_registration(sessions, event_id, "participant-a")

    with pytest.raises(EventFull):
        register_participant(sessions, event_id, "participant-c")
    registration_id = register_participant(sessions, event_id, "participant-c", join_waitlist=True)
    with sessions() as session:
        assert session.get(Registration, registration_id).status == "waitlisted"


def test_expired_offer_releases_seat_to_next_participant(sessions: sessionmaker[Session]) -> None:
    event_id, ids = setup_queue(sessions, "participant-b", "participant-c")
    cancel_registration(sessions, event_id, "participant-a")
    first = get_offers(sessions, event_id)[0]

    next_ids = issue_waitlist_offers(sessions, event_id, now=first.expires_at)

    offers = get_offers(sessions, event_id)
    assert next_ids == [offers[-1].id]
    assert offers[0].status == "expired"
    assert offers[1].registration_id == ids["participant-c"]
    assert offers[1].status == "pending"
    with sessions() as session:
        assert session.get(Registration, ids["participant-b"]).status == "cancelled"


def test_expired_offer_cannot_be_accepted_and_is_reconciled(sessions: sessionmaker[Session]) -> None:
    event_id, _ = setup_queue(sessions, "participant-b", "participant-c")
    cancel_registration(sessions, event_id, "participant-a")
    offer = get_offers(sessions, event_id)[0]

    with pytest.raises(WaitlistOfferExpired):
        accept_waitlist_offer(sessions, offer.id, "participant-b", now=offer.expires_at)

    offers = get_offers(sessions, event_id)
    assert [offer.status for offer in offers] == ["expired", "pending"]
    with pytest.raises(WaitlistOfferUnavailable):
        accept_waitlist_offer(sessions, offers[0].id, "participant-b")


def test_cancel_waitlist_with_offer_reassigns_to_next(sessions: sessionmaker[Session]) -> None:
    event_id, ids = setup_queue(sessions, "participant-b", "participant-c")
    cancel_registration(sessions, event_id, "participant-a")

    assert cancel_registration(sessions, event_id, "participant-b")
    offers = get_offers(sessions, event_id)
    assert [o.status for o in offers] == ["cancelled", "pending"]
    assert offers[1].registration_id == ids["participant-c"]
    with pytest.raises(WaitlistOfferUnavailable):
        accept_waitlist_offer(sessions, offers[0].id, "participant-b")


def test_expired_participant_can_rejoin_at_tail(sessions: sessionmaker[Session]) -> None:
    event_id, _ = setup_queue(sessions, "participant-b", "participant-c")
    cancel_registration(sessions, event_id, "participant-a")
    offer = get_offers(sessions, event_id)[0]
    issue_waitlist_offers(sessions, event_id, now=offer.expires_at)

    new_id = register_participant(sessions, event_id, "participant-b", join_waitlist=True)

    with sessions() as session:
        queue = session.scalars(
            select(Registration.participant_id)
            .where(Registration.event_id == event_id, Registration.status == "waitlisted")
            .order_by(Registration.id)
        ).all()
        assert session.get(Registration, new_id).status == "waitlisted"
    assert queue == ["participant-c", "participant-b"]


def test_no_pending_offers_when_event_is_full(sessions: sessionmaker[Session]) -> None:
    event_id, _ = setup_queue(sessions, "participant-b")
    assert issue_waitlist_offers(sessions, event_id) == []
    assert get_offers(sessions, event_id) == []


def test_issue_offers_is_idempotent(sessions: sessionmaker[Session]) -> None:
    event_id, _ = setup_queue(sessions, "participant-b")
    cancel_registration(sessions, event_id, "participant-a")

    assert issue_waitlist_offers(sessions, event_id) == []
    assert len(get_offers(sessions, event_id)) == 1


def test_expiry_with_no_queue_releases_seat_for_direct_registration(sessions: sessionmaker[Session]) -> None:
    event_id, _ = setup_queue(sessions, "participant-b")
    cancel_registration(sessions, event_id, "participant-a")
    offer = get_offers(sessions, event_id)[0]
    issue_waitlist_offers(sessions, event_id, now=offer.expires_at)

    confirmed_id = register_participant(sessions, event_id, "participant-c")
    with sessions() as session:
        assert session.get(Registration, confirmed_id).status == "confirmed"


def test_offer_can_only_be_accepted_by_owner(sessions: sessionmaker[Session]) -> None:
    event_id, _ = setup_queue(sessions, "participant-b")
    cancel_registration(sessions, event_id, "participant-a")
    offer = get_offers(sessions, event_id)[0]

    with pytest.raises(WaitlistOfferNotFound):
        accept_waitlist_offer(sessions, offer.id, "participant-c")
    with pytest.raises(WaitlistOfferNotFound):
        accept_waitlist_offer(sessions, 9999, "participant-b")
    assert get_offers(sessions, event_id)[0].status == "pending"


def test_offer_cannot_be_accepted_if_event_is_cancelled(sessions: sessionmaker[Session]) -> None:
    event_id, ids = setup_queue(sessions, "participant-b")
    cancel_registration(sessions, event_id, "participant-a")
    offer = get_offers(sessions, event_id)[0]
    with sessions.begin() as session:
        session.get(Event, event_id).status = "cancelled"

    with pytest.raises(WaitlistOfferUnavailable):
        accept_waitlist_offer(sessions, offer.id, "participant-b")
    with sessions() as session:
        assert session.get(Registration, ids["participant-b"]).status == "waitlisted"


def test_offer_cannot_overbook_when_existing_data_has_used_seat(sessions: sessionmaker[Session]) -> None:
    event_id, _ = setup_queue(sessions, "participant-b")
    cancel_registration(sessions, event_id, "participant-a")
    offer = get_offers(sessions, event_id)[0]
    with sessions.begin() as session:
        session.add(Registration(event_id=event_id, participant_id="legacy", status="confirmed"))

    with pytest.raises(WaitlistOfferUnavailable):
        accept_waitlist_offer(sessions, offer.id, "participant-b")
    assert get_offers(sessions, event_id)[0].status == "pending"


def test_concurrent_offer_issue_never_reserves_seat_twice(sessions: sessionmaker[Session]) -> None:
    event_id, ids = setup_queue(sessions, "participant-b", "participant-c")
    with sessions.begin() as session:
        session.get(Registration, ids["participant-a"]).status = "cancelled"

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(lambda _: issue_waitlist_offers(sessions, event_id), range(2)))

    assert sorted(map(len, results)) == [0, 1]
    assert len(get_offers(sessions, event_id)) == 1


def test_concurrent_offer_acceptance_is_idempotent(sessions: sessionmaker[Session]) -> None:
    event_id, ids = setup_queue(sessions, "participant-b")
    cancel_registration(sessions, event_id, "participant-a")
    offer = get_offers(sessions, event_id)[0]

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(lambda _: accept_waitlist_offer(sessions, offer.id, "participant-b"), range(2)))

    assert sorted(results) == [False, True]
    with sessions() as session:
        assert session.get(Registration, ids["participant-b"]).status == "confirmed"
        assert session.scalar(select(func.count(Registration.id)).where(Registration.status == "confirmed")) == 1


def test_event_not_found(sessions: sessionmaker[Session]) -> None:
    with pytest.raises(WaitlistEventNotFound):
        issue_waitlist_offers(sessions, 999)


def test_explicit_allocation_reserves_only_available_seats(sessions: sessionmaker[Session]) -> None:
    event_id, ids = setup_queue(sessions, "participant-b", "participant-c", "participant-d")
    with sessions.begin() as session:
        session.get(Event, event_id).capacity = 2
        session.get(Registration, ids["participant-a"]).status = "cancelled"

    created = issue_waitlist_offers(sessions, event_id)
    offers = get_offers(sessions, event_id)
    assert created == [offer.id for offer in offers]
    assert [offer.registration_id for offer in offers] == [ids["participant-b"], ids["participant-c"]]


def test_accept_before_expiry(sessions: sessionmaker[Session]) -> None:
    event_id, _ = setup_queue(sessions, "participant-b")
    cancel_registration(sessions, event_id, "participant-a")
    offer = get_offers(sessions, event_id)[0]
    assert accept_waitlist_offer(sessions, offer.id, "participant-b", now=offer.expires_at - timedelta(microseconds=1))
