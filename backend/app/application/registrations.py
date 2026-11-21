from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.application.waitlist_offers import allocate_waitlist_offers, utc_now
from app.application.audience import validate_interest_answers, save_interest_answers
from app.application.notifications import enqueue
from app.domain.models import (
    Event,
    EventStatus,
    Registration,
    RegistrationStatus,
    WaitlistOffer,
    WaitlistOfferStatus,
)


class RegistrationError(Exception):
    pass


class EventNotFound(RegistrationError):
    pass


class RegistrationClosed(RegistrationError):
    pass


class DuplicateRegistration(RegistrationError):
    pass


class EventFull(RegistrationError):
    pass


def register_participant(
    sessions: sessionmaker[Session],
    event_id: int,
    participant_id: str,
    *,
    join_waitlist: bool = False,
    interest_answers: list[tuple[int, str]] | None = None,
    interest_consent: bool = False,
) -> int:
    if not participant_id.strip():
        raise ValueError("participant_id cannot be empty")
    if interest_answers and not interest_consent:
        raise ValueError("Interest answers require explicit consent")

    with sessions() as session:
        with session.begin():
            # Serialize capacity checks and inserts across SQLite connections.
            session.connection().exec_driver_sql("BEGIN IMMEDIATE")

            event = session.get(Event, event_id)
            if event is None:
                raise EventNotFound("Event does not exist")
            if event.status != EventStatus.PUBLISHED.value:
                raise RegistrationClosed("Event is not published")
            now = utc_now()
            if event.registration_opens_at is not None and now < event.registration_opens_at:
                raise RegistrationClosed("Registration has not opened")
            if event.registration_closes_at is not None and now >= event.registration_closes_at:
                raise RegistrationClosed("Registration has closed")
            answers = interest_answers or []
            validate_interest_answers(session, event_id, answers)
            allocate_waitlist_offers(session, event_id, now)

            existing_registration_id = session.scalar(
                select(Registration.id).where(
                    Registration.event_id == event_id,
                    Registration.participant_id == participant_id,
                    Registration.status.in_(
                        (
                            RegistrationStatus.CONFIRMED.value,
                            RegistrationStatus.WAITLISTED.value,
                        )
                    ),
                )
            )
            if existing_registration_id is not None:
                raise DuplicateRegistration("Participant is already registered")

            confirmed_count = session.scalar(
                select(func.count(Registration.id)).where(
                    Registration.event_id == event_id,
                    Registration.status == RegistrationStatus.CONFIRMED.value,
                )
            )
            waiting_participant_id = (
                session.scalar(
                    select(Registration.id)
                    .where(
                        Registration.event_id == event_id,
                        Registration.status == RegistrationStatus.WAITLISTED.value,
                    )
                    .limit(1)
                )
                if event.waitlist_enabled
                else None
            )
            reserved_count = session.scalar(
                select(func.count(WaitlistOffer.id))
                .join(Registration, WaitlistOffer.registration_id == Registration.id)
                .where(
                    Registration.event_id == event_id,
                    WaitlistOffer.status == WaitlistOfferStatus.PENDING.value,
                )
            )
            direct_seat_available = (
                confirmed_count + reserved_count < event.capacity
                and waiting_participant_id is None
            )
            if direct_seat_available:
                status = RegistrationStatus.CONFIRMED.value
            elif event.waitlist_enabled and join_waitlist:
                status = RegistrationStatus.WAITLISTED.value
            else:
                raise EventFull("Event has no directly available seats")

            registration = Registration(
                event_id=event_id,
                participant_id=participant_id,
                status=status,
            )
            session.add(registration)
            session.flush()
            save_interest_answers(session, registration.id, answers)
            enqueue(
                session, recipient_id=participant_id, event_id=event_id,
                kind="registration_confirmed" if status == "confirmed" else "registration_waitlisted",
                title="Registration confirmed" if status == "confirmed" else "Added to waitlist",
                message=(f"You have a confirmed place at {event.title}." if status == "confirmed"
                         else f"You joined the waitlist for {event.title}."),
                dedupe_key=f"registration:{registration.id}",
            )
            return registration.id


class RegistrationNotFound(RegistrationError):
    pass


def cancel_registration(
    sessions: sessionmaker[Session], event_id: int, participant_id: str
) -> bool:
    if not participant_id.strip():
        raise ValueError("participant_id cannot be empty")

    with sessions() as session:
        with session.begin():
            session.connection().exec_driver_sql("BEGIN IMMEDIATE")

            if session.get(Event, event_id) is None:
                raise EventNotFound("Event does not exist")

            registration = session.scalar(
                select(Registration).where(
                    Registration.event_id == event_id,
                    Registration.participant_id == participant_id,
                    Registration.status.in_(
                        (
                            RegistrationStatus.CONFIRMED.value,
                            RegistrationStatus.WAITLISTED.value,
                        )
                    ),
                )
            )
            if registration is None:
                cancelled_id = session.scalar(
                    select(Registration.id).where(
                        Registration.event_id == event_id,
                        Registration.participant_id == participant_id,
                        Registration.status == RegistrationStatus.CANCELLED.value,
                    ).limit(1)
                )
                if cancelled_id is None:
                    raise RegistrationNotFound("Participant has no registration")
                return False

            registration.status = RegistrationStatus.CANCELLED.value
            pending_offers = session.scalars(
                select(WaitlistOffer).where(
                    WaitlistOffer.registration_id == registration.id,
                    WaitlistOffer.status == WaitlistOfferStatus.PENDING.value,
                )
            ).all()
            for offer in pending_offers:
                offer.status = WaitlistOfferStatus.CANCELLED.value
            session.flush()
            allocate_waitlist_offers(session, event_id, utc_now())
            return True
