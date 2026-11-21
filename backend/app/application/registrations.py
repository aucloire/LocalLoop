from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.domain.models import Event, EventStatus, Registration, RegistrationStatus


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
    sessions: sessionmaker[Session], event_id: int, participant_id: str
) -> int:
    if not participant_id.strip():
        raise ValueError("participant_id cannot be empty")

    with sessions() as session:
        with session.begin():
            # Serialize capacity checks and inserts across SQLite connections.
            session.connection().exec_driver_sql("BEGIN IMMEDIATE")

            event = session.get(Event, event_id)
            if event is None:
                raise EventNotFound("Event does not exist")
            if event.status != EventStatus.PUBLISHED.value:
                raise RegistrationClosed("Event is not published")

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
            if confirmed_count >= event.capacity:
                raise EventFull("Event has no remaining capacity")

            registration = Registration(
                event_id=event_id,
                participant_id=participant_id,
                status=RegistrationStatus.CONFIRMED.value,
            )
            session.add(registration)
            session.flush()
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
            return True
