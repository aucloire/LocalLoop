from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.application.notifications import enqueue
from app.domain.models import (
    Event,
    EventStatus,
    Registration,
    RegistrationStatus,
    WaitlistOffer,
    WaitlistOfferStatus,
)

OFFER_DURATION = timedelta(hours=24)


@dataclass(frozen=True)
class PendingWaitlistOffer:
    id: int
    event_id: int
    expires_at: datetime


class WaitlistOfferError(Exception):
    pass


class WaitlistEventNotFound(WaitlistOfferError):
    pass


class WaitlistOfferNotFound(WaitlistOfferError):
    pass


class WaitlistOfferUnavailable(WaitlistOfferError):
    pass


class WaitlistOfferExpired(WaitlistOfferUnavailable):
    pass


def utc_now(now: datetime | None = None) -> datetime:
    value = now if now is not None else datetime.now(UTC)
    return value.astimezone(UTC).replace(tzinfo=None) if value.tzinfo else value


def allocate_waitlist_offers(
    session: Session, event_id: int, now: datetime
) -> list[int]:
    expired = session.scalars(
        select(WaitlistOffer)
        .join(Registration, WaitlistOffer.registration_id == Registration.id)
        .where(
            Registration.event_id == event_id,
            WaitlistOffer.status == WaitlistOfferStatus.PENDING.value,
            WaitlistOffer.expires_at <= now,
        )
    ).all()
    for offer in expired:
        offer.status = WaitlistOfferStatus.EXPIRED.value
        registration = session.get(Registration, offer.registration_id)
        if registration.status == RegistrationStatus.WAITLISTED.value:
            registration.status = RegistrationStatus.CANCELLED.value
    session.flush()

    event = session.get(Event, event_id)
    if event is None:
        raise WaitlistEventNotFound("Event does not exist")
    if not event.waitlist_enabled or event.status != EventStatus.PUBLISHED.value:
        return []

    confirmed = session.scalar(
        select(func.count(Registration.id)).where(
            Registration.event_id == event_id,
            Registration.status == RegistrationStatus.CONFIRMED.value,
        )
    )
    reserved = session.scalar(
        select(func.count(WaitlistOffer.id))
        .join(Registration, WaitlistOffer.registration_id == Registration.id)
        .where(
            Registration.event_id == event_id,
            WaitlistOffer.status == WaitlistOfferStatus.PENDING.value,
        )
    )
    available = event.capacity - confirmed - reserved
    if available <= 0:
        return []

    has_pending_offer = (
        select(WaitlistOffer.id)
        .where(
            WaitlistOffer.registration_id == Registration.id,
            WaitlistOffer.status == WaitlistOfferStatus.PENDING.value,
        )
        .exists()
    )
    candidates = session.scalars(
        select(Registration)
        .where(
            Registration.event_id == event_id,
            Registration.status == RegistrationStatus.WAITLISTED.value,
            ~has_pending_offer,
        )
        .order_by(Registration.id)
        .limit(available)
    ).all()
    offers = [
        WaitlistOffer(
            registration_id=registration.id,
            status=WaitlistOfferStatus.PENDING.value,
            expires_at=now + OFFER_DURATION,
        )
        for registration in candidates
    ]
    session.add_all(offers)
    session.flush()
    for registration, offer in zip(candidates, offers, strict=True):
        enqueue(
            session, recipient_id=registration.participant_id, event_id=event_id,
            offer_id=offer.id, kind="seat_offer", title="A seat is available",
            message=f"A seat is available for {event.title}. Accept your offer before it expires.",
            dedupe_key=f"offer:{offer.id}",
        )
    return [offer.id for offer in offers]


def issue_waitlist_offers(
    sessions: sessionmaker[Session], event_id: int, *, now: datetime | None = None
) -> list[int]:
    timestamp = utc_now(now)
    with sessions.begin() as session:
        session.connection().exec_driver_sql("BEGIN IMMEDIATE")
        return allocate_waitlist_offers(session, event_id, timestamp)


def accept_waitlist_offer(
    sessions: sessionmaker[Session],
    offer_id: int,
    participant_id: str,
    *,
    now: datetime | None = None,
) -> bool:
    if not participant_id.strip():
        raise ValueError("participant_id cannot be empty")

    timestamp = utc_now(now)
    has_expired = False
    with sessions.begin() as session:
        session.connection().exec_driver_sql("BEGIN IMMEDIATE")
        offer = session.get(WaitlistOffer, offer_id)
        registration = (
            session.get(Registration, offer.registration_id) if offer else None
        )
        if registration is None or registration.participant_id != participant_id:
            raise WaitlistOfferNotFound("Offer does not exist")
        if offer.status == WaitlistOfferStatus.ACCEPTED.value:
            return False
        if offer.status != WaitlistOfferStatus.PENDING.value:
            raise WaitlistOfferUnavailable("Offer is no longer active")
        if offer.expires_at <= timestamp:
            allocate_waitlist_offers(session, registration.event_id, timestamp)
            has_expired = True
        else:
            event = session.get(Event, registration.event_id)
            if (
                event is None
                or event.status != EventStatus.PUBLISHED.value
                or registration.status != RegistrationStatus.WAITLISTED.value
            ):
                raise WaitlistOfferUnavailable("Offer cannot be accepted")
            confirmed = session.scalar(
                select(func.count(Registration.id)).where(
                    Registration.event_id == event.id,
                    Registration.status == RegistrationStatus.CONFIRMED.value,
                )
            )
            reserved = session.scalar(
                select(func.count(WaitlistOffer.id))
                .join(Registration, WaitlistOffer.registration_id == Registration.id)
                .where(
                    Registration.event_id == event.id,
                    WaitlistOffer.status == WaitlistOfferStatus.PENDING.value,
                )
            )
            if confirmed >= event.capacity or confirmed + reserved > event.capacity:
                raise WaitlistOfferUnavailable("Event capacity has been exhausted")
            registration.status = RegistrationStatus.CONFIRMED.value
            offer.status = WaitlistOfferStatus.ACCEPTED.value
            enqueue(
                session, recipient_id=participant_id, event_id=event.id,
                offer_id=offer.id, kind="offer_accepted", title="Seat confirmed",
                message=f"Your seat at {event.title} is confirmed.",
                dedupe_key=f"offer-accepted:{offer.id}",
            )
    if has_expired:
        raise WaitlistOfferExpired("Offer has expired")
    return True


def list_pending_waitlist_offers(
    sessions: sessionmaker[Session],
    participant_id: str,
    *,
    now: datetime | None = None,
) -> list[PendingWaitlistOffer]:
    if not participant_id.strip():
        raise ValueError("participant_id cannot be empty")

    timestamp = utc_now(now)
    with sessions() as session:
        rows = session.execute(
            select(WaitlistOffer.id, Registration.event_id, WaitlistOffer.expires_at)
            .join(Registration, WaitlistOffer.registration_id == Registration.id)
            .join(Event, Registration.event_id == Event.id)
            .where(
                Registration.participant_id == participant_id,
                Registration.status == RegistrationStatus.WAITLISTED.value,
                WaitlistOffer.status == WaitlistOfferStatus.PENDING.value,
                WaitlistOffer.expires_at > timestamp,
                Event.status == EventStatus.PUBLISHED.value,
            )
            .order_by(WaitlistOffer.expires_at, WaitlistOffer.id)
        ).all()
    return [
        PendingWaitlistOffer(
            id=offer_id,
            event_id=event_id,
            expires_at=expires_at.replace(tzinfo=UTC),
        )
        for offer_id, event_id, expires_at in rows
    ]
