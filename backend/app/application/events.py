from datetime import UTC, datetime

from sqlalchemy.orm import Session, sessionmaker

from app.domain.models import Event, EventFormat, EventStatus


class EventManagementError(Exception):
    pass


class EventNotFound(EventManagementError):
    pass


class EventForbidden(EventManagementError):
    pass


class EventNotPublishable(EventManagementError):
    pass


def _utc_naive(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value.astimezone(UTC).replace(tzinfo=None) if value.tzinfo else value


def create_event_draft(
    sessions: sessionmaker[Session],
    *,
    organizer_id: str,
    title: str,
    capacity: int,
    waitlist_enabled: bool = False,
    event_format: EventFormat | str | None = None,
    starts_at: datetime | None = None,
    ends_at: datetime | None = None,
    location: str | None = None,
) -> int:
    if not organizer_id.strip():
        raise ValueError("organizer_id cannot be empty")
    if not title.strip():
        raise ValueError("title cannot be empty")
    if len(title.strip()) > 200:
        raise ValueError("title cannot exceed 200 characters")
    if capacity <= 0:
        raise ValueError("capacity must be positive")
    if location is not None and len(location.strip()) > 240:
        raise ValueError("location cannot exceed 240 characters")

    format_value = EventFormat(event_format).value if event_format is not None else None
    cleaned_location = location.strip() or None if location is not None else None
    with sessions.begin() as session:
        event = Event(
            organizer_id=organizer_id.strip(),
            title=title.strip(),
            capacity=capacity,
            waitlist_enabled=waitlist_enabled,
            event_format=format_value,
            starts_at=_utc_naive(starts_at),
            ends_at=_utc_naive(ends_at),
            location=cleaned_location,
            status=EventStatus.DRAFT.value,
        )
        session.add(event)
        session.flush()
        return event.id


def publish_event(
    sessions: sessionmaker[Session], event_id: int, organizer_id: str
) -> bool:
    identity = organizer_id.strip()
    if not identity:
        raise ValueError("organizer_id cannot be empty")

    with sessions.begin() as session:
        session.connection().exec_driver_sql("BEGIN IMMEDIATE")
        event = session.get(Event, event_id)
        if event is None:
            raise EventNotFound("Event does not exist")
        if event.organizer_id is None or event.organizer_id != identity:
            raise EventForbidden("Only the event organizer can publish this event")
        if event.status == EventStatus.PUBLISHED.value:
            return False
        if event.status != EventStatus.DRAFT.value:
            raise EventNotPublishable("Only draft events can be published")
        if not event.title.strip():
            raise EventNotPublishable("Event title is required")
        if event.event_format is None or event.starts_at is None or event.ends_at is None:
            raise EventNotPublishable("Event format and schedule are required")
        if event.ends_at <= event.starts_at:
            raise EventNotPublishable("Event must end after it starts")
        if event.event_format == EventFormat.IN_PERSON.value and not (
            event.location and event.location.strip()
        ):
            raise EventNotPublishable("In-person events require a location")

        event.status = EventStatus.PUBLISHED.value
        return True
