from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.application.registrations import EventNotFound
from app.domain.models import (
    AttendanceIntent,
    Event,
    EventStatus,
    Reconfirmation,
    Registration,
    RegistrationStatus,
)


class ReconfirmationUnavailable(Exception):
    pass


def respond_to_reconfirmation(
    sessions: sessionmaker[Session],
    event_id: int,
    participant_id: str,
    intent: AttendanceIntent | str,
    *,
    now: datetime | None = None,
) -> bool:
    if not participant_id.strip():
        raise ValueError("participant_id cannot be empty")
    response = AttendanceIntent(intent).value
    timestamp = now if now is not None else datetime.now(UTC)
    responded_at = (
        timestamp.astimezone(UTC).replace(tzinfo=None)
        if timestamp.tzinfo
        else timestamp
    )

    with sessions.begin() as session:
        session.connection().exec_driver_sql("BEGIN IMMEDIATE")
        event = session.get(Event, event_id)
        if event is None:
            raise EventNotFound("Event does not exist")
        if event.status != EventStatus.PUBLISHED.value:
            raise ReconfirmationUnavailable("Event does not accept reconfirmations")

        registration = session.scalar(
            select(Registration).where(
                Registration.event_id == event_id,
                Registration.participant_id == participant_id,
                Registration.status == RegistrationStatus.CONFIRMED.value,
            )
        )
        if registration is None:
            raise ReconfirmationUnavailable("A confirmed registration is required")

        reconfirmation = session.scalar(
            select(Reconfirmation).where(
                Reconfirmation.registration_id == registration.id
            )
        )
        if reconfirmation is None:
            session.add(
                Reconfirmation(
                    registration_id=registration.id,
                    intent=response,
                    responded_at=responded_at,
                )
            )
        elif reconfirmation.intent == response:
            return False
        else:
            reconfirmation.intent = response
            reconfirmation.responded_at = responded_at

        return True
