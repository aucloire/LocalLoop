from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.application.registrations import EventNotFound
from app.application.notifications import enqueue
from app.application.waitlist_offers import utc_now
from app.domain.models import (
    AttendanceRecord,
    Event,
    EventStatus,
    Registration,
    RegistrationStatus,
)


class CheckInError(Exception):
    pass


class CheckInForbidden(CheckInError):
    pass


class CheckInUnavailable(CheckInError):
    pass


def check_in_participant(
    sessions: sessionmaker[Session],
    event_id: int,
    participant_id: str,
    organizer_id: str,
    *,
    now: datetime | None = None,
) -> bool:
    if not participant_id.strip() or not organizer_id.strip():
        raise ValueError("participant_id and organizer_id cannot be empty")

    with sessions.begin() as session:
        session.connection().exec_driver_sql("BEGIN IMMEDIATE")
        event = session.get(Event, event_id)
        if event is None:
            raise EventNotFound("Event does not exist")
        if event.organizer_id is None or event.organizer_id != organizer_id:
            raise CheckInForbidden("Only the event organizer can record attendance")
        if event.status != EventStatus.PUBLISHED.value:
            raise CheckInUnavailable("Event does not accept check-ins")

        registration = session.scalar(
            select(Registration).where(
                Registration.event_id == event_id,
                Registration.participant_id == participant_id,
                Registration.status == RegistrationStatus.CONFIRMED.value,
            )
        )
        if registration is None:
            raise CheckInUnavailable("A confirmed registration is required")

        existing = session.scalar(
            select(AttendanceRecord.id).where(
                AttendanceRecord.event_id == event_id,
                AttendanceRecord.participant_id == participant_id,
            )
        )
        if existing is not None:
            return False

        session.add(
            AttendanceRecord(
                event_id=event_id,
                registration_id=registration.id,
                participant_id=participant_id,
                checked_in_by=organizer_id,
                checked_in_at=utc_now(now),
            )
        )
        enqueue(
            session, recipient_id=participant_id, event_id=event_id,
            kind="checked_in", title="Check-in recorded",
            message=f"Your attendance at {event.title} was recorded.",
            dedupe_key=f"check-in:{registration.id}",
        )
        return True
