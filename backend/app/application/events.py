"""Event draft lifecycle with transactional organizer ownership checks."""
from datetime import UTC, datetime
from math import isfinite

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.application.notifications import enqueue
from app.domain.models import (
    Event, EventFormat, EventStatus, Registration, RegistrationStatus,
    WaitlistOffer, WaitlistOfferStatus,
)


class EventManagementError(Exception):
    pass


class EventNotFound(EventManagementError):
    pass


class EventForbidden(EventManagementError):
    pass


class EventNotPublishable(EventManagementError):
    pass


class EventNotEditable(EventManagementError):
    pass


def _utc_naive(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value.astimezone(UTC).replace(tzinfo=None) if value.tzinfo else value


def _validate_fields(fields: dict[str, object]) -> dict[str, object]:
    normalized = fields.copy()
    if "title" in normalized:
        value = normalized["title"]
        if not isinstance(value, str) or not value.strip() or len(value.strip()) > 200:
            raise ValueError("title must be 1-200 nonblank characters")
        normalized["title"] = value.strip()
    if "capacity" in normalized:
        capacity = normalized["capacity"]
        if type(capacity) is not int or capacity <= 0:
            raise ValueError("capacity must be positive")
    if "event_format" in normalized:
        format_value = normalized["event_format"]
        normalized["event_format"] = EventFormat(format_value).value if format_value is not None else None
    for name, maximum in (("category", 64), ("description", 2000), ("location", 240)):
        if name in normalized and normalized[name] is not None:
            value = normalized[name]
            if not isinstance(value, str) or len(value.strip()) > maximum:
                raise ValueError(f"{name} exceeds its character limit")
            normalized[name] = value.strip() or None
    for name, minimum, maximum in (("latitude", -90, 90), ("longitude", -180, 180)):
        if name in normalized and normalized[name] is not None:
            value = normalized[name]
            if type(value) not in (float, int) or not isfinite(value) or not minimum <= value <= maximum:
                raise ValueError(f"{name} must be finite and between {minimum} and {maximum}")
    if "venue_type" in normalized and normalized["venue_type"] not in (None, "indoor", "outdoor", "mixed", "unknown"):
        raise ValueError("Unsupported venue_type")
    facility_id = normalized.get("courtslot_facility_id")
    if facility_id is not None:
        if not isinstance(facility_id, str) or not facility_id.strip() or len(facility_id.strip()) > 128:
            raise ValueError("courtslot_facility_id must be 1-128 nonblank characters")
        normalized["courtslot_facility_id"] = facility_id.strip()
    for name in ("starts_at", "ends_at", "registration_opens_at", "registration_closes_at"):
        if name in normalized:
            normalized[name] = _utc_naive(normalized[name])
    return normalized


def _normalize_venue(fields: dict[str, object], event: Event | None = None) -> None:
    def current(name: str) -> object:
        return getattr(event, name) if event is not None else None

    def next_value(name: str) -> object:
        return fields.get(name, current(name))

    if event is not None:
        location_changed = next_value("location") != event.location
        facility_changed = ("courtslot_facility_id" in fields and
                            fields["courtslot_facility_id"] is not None and
                            fields["courtslot_facility_id"] != event.courtslot_facility_id)
        if location_changed or facility_changed:
            for name in ("latitude", "longitude", "venue_type"):
                fields.setdefault(name, None)
        if location_changed or any(next_value(name) != current(name) for name in ("latitude", "longitude")):
            fields.setdefault("courtslot_facility_id", None)
        if next_value("event_format") == EventFormat.ONLINE.value and event.event_format != EventFormat.ONLINE.value:
            for name in ("latitude", "longitude", "venue_type", "courtslot_facility_id"):
                fields.setdefault(name, None)
    if (next_value("latitude") is None) != (next_value("longitude") is None):
        raise ValueError("latitude and longitude must both be provided or both omitted")
    if next_value("courtslot_facility_id") is not None and (
        next_value("event_format") != EventFormat.IN_PERSON.value or not next_value("location")
    ):
        raise ValueError("A CourtSlot facility requires an in-person event with a location")


def _validate_publishable(event: Event) -> None:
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
    if (
        event.registration_opens_at is not None and
        event.registration_closes_at is not None and
        event.registration_opens_at >= event.registration_closes_at
    ):
        raise EventNotPublishable("Registration opening must precede closing")
    if event.registration_opens_at is not None and event.registration_opens_at >= event.starts_at:
        raise EventNotPublishable("Registration must open before the event starts")
    if event.registration_closes_at is not None and event.registration_closes_at > event.starts_at:
        raise EventNotPublishable("Registration must close before the event starts")


def create_event_draft(
    sessions: sessionmaker[Session], *, organizer_id: str, title: str, capacity: int,
    waitlist_enabled: bool = False, event_format: EventFormat | str | None = None,
    starts_at: datetime | None = None, ends_at: datetime | None = None,
    location: str | None = None, category: str | None = None,
    description: str | None = None, registration_opens_at: datetime | None = None,
    registration_closes_at: datetime | None = None,
    latitude: float | None = None, longitude: float | None = None,
    venue_type: str | None = None, courtslot_facility_id: str | None = None,
) -> int:
    if not organizer_id.strip():
        raise ValueError("organizer_id cannot be empty")
    fields = _validate_fields(dict(
        title=title, capacity=capacity, waitlist_enabled=waitlist_enabled,
        event_format=event_format, starts_at=starts_at, ends_at=ends_at,
        location=location, category=category, description=description,
        registration_opens_at=registration_opens_at,
        registration_closes_at=registration_closes_at,
        latitude=latitude, longitude=longitude, venue_type=venue_type,
        courtslot_facility_id=courtslot_facility_id,
    ))
    _normalize_venue(fields)
    with sessions.begin() as session:
        event = Event(organizer_id=organizer_id.strip(), **fields, status=EventStatus.DRAFT.value)
        session.add(event)
        session.flush()
        return event.id


def update_event_draft(
    sessions: sessionmaker[Session], event_id: int, organizer_id: str,
    **changes: object,
) -> None:
    if not organizer_id.strip():
        raise ValueError("organizer_id cannot be empty")
    allowed = {
        "title", "category", "description", "capacity", "waitlist_enabled",
        "event_format", "starts_at", "ends_at", "location", "registration_opens_at",
        "registration_closes_at", "latitude", "longitude", "venue_type", "courtslot_facility_id",
    }
    if not changes.keys() <= allowed:
        raise ValueError("Unknown event field")
    fields = _validate_fields(changes)
    with sessions.begin() as session:
        session.connection().exec_driver_sql("BEGIN IMMEDIATE")
        event = session.get(Event, event_id)
        if event is None:
            raise EventNotFound("Event does not exist")
        if event.organizer_id != organizer_id.strip():
            raise EventForbidden("Only the event organizer can update this event")
        if event.status != EventStatus.DRAFT.value:
            raise EventNotEditable("Only draft events can be edited")
        _normalize_venue(fields, event)
        for name, value in fields.items():
            setattr(event, name, value)


def update_published_event(
    sessions: sessionmaker[Session], event_id: int, organizer_id: str, **changes: object,
) -> tuple[bool, int]:
    """Correct an upcoming published event; notify registrants of logistics changes."""
    from uuid import uuid4

    logistics = {"starts_at", "ends_at", "location", "latitude", "longitude", "venue_type", "courtslot_facility_id"}
    allowed = {"title", "category", "description"} | logistics
    if not changes.keys() <= allowed:
        raise ValueError("Only public event details and logistics may be edited")
    fields = _validate_fields(changes)
    with sessions.begin() as session:
        session.connection().exec_driver_sql("BEGIN IMMEDIATE")
        event = session.get(Event, event_id)
        if event is None:
            raise EventNotFound("Event does not exist")
        if event.organizer_id != organizer_id.strip() or not organizer_id.strip():
            raise EventForbidden("Only the owning organizer can edit this event")
        if event.status != EventStatus.PUBLISHED.value:
            raise EventNotEditable("Only upcoming published events can be edited")
        now = datetime.now(UTC).replace(tzinfo=None)
        if event.starts_at is None or event.starts_at <= now:
            raise EventNotEditable("Events cannot be edited after they start")
        _normalize_venue(fields, event)
        changed = {key: value for key, value in fields.items() if getattr(event, key) != value}
        if not changed:
            return False, 0
        starts = changed.get("starts_at", event.starts_at)
        ends = changed.get("ends_at", event.ends_at)
        location = changed.get("location", event.location)
        if starts is None or ends is None or starts <= now or ends <= starts:
            raise ValueError("The updated event must start in the future and end afterward")
        if event.registration_closes_at is not None and event.registration_closes_at > starts:
            raise ValueError("The registration deadline cannot be after the updated start")
        if event.event_format == EventFormat.IN_PERSON.value and not (location and str(location).strip()):
            raise ValueError("In-person events require a location")
        for key, value in changed.items():
            setattr(event, key, value)
        if not (logistics & changed.keys()):
            return True, 0
        active = session.scalars(select(Registration).where(
            Registration.event_id == event_id,
            Registration.status.in_((RegistrationStatus.CONFIRMED.value, RegistrationStatus.WAITLISTED.value)),
        )).all()
        revision = uuid4().hex
        for registration in active:
            enqueue(
                session, recipient_id=registration.participant_id, event_id=event_id,
                kind="event_updated", title="Event schedule or location updated",
                message="The organizer updated the time or location. Review the event details before attending.",
                dedupe_key=f"event-updated:{event_id}:{revision}:{registration.id}",
            )
        return True, len(active)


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
        _validate_publishable(event)
        event.status = EventStatus.PUBLISHED.value
        return True


def cancel_event(
    sessions: sessionmaker[Session], event_id: int, organizer_id: str, reason: str
) -> bool:
    """Cancel an event and all active participation in one SQLite transaction."""
    if not organizer_id.strip():
        raise ValueError("organizer_id cannot be empty")
    cleaned_reason = reason.strip()
    if not 1 <= len(cleaned_reason) <= 500:
        raise ValueError("Cancellation reason is required (1-500 characters)")
    with sessions.begin() as session:
        session.connection().exec_driver_sql("BEGIN IMMEDIATE")
        event = session.get(Event, event_id)
        if event is None:
            raise EventNotFound("Event does not exist")
        if event.organizer_id != organizer_id.strip():
            raise EventForbidden("Only the event organizer can cancel this event")
        if event.status == EventStatus.CANCELLED.value:
            return False
        event.status = EventStatus.CANCELLED.value
        event.cancellation_reason = cleaned_reason
        active = session.scalars(
            select(Registration).where(
                Registration.event_id == event_id,
                Registration.status.in_((RegistrationStatus.CONFIRMED.value, RegistrationStatus.WAITLISTED.value)),
            )
        ).all()
        for item in active:
            item.status = RegistrationStatus.CANCELLED.value
            enqueue(
                session, recipient_id=item.participant_id, event_id=event_id,
                kind="event_cancelled", title="Event cancelled",
                message=f"{event.title} has been cancelled. Your registration is no longer active.",
                dedupe_key=f"event-cancelled:{event_id}:{item.id}",
            )
        offers = session.scalars(
            select(WaitlistOffer).join(Registration, WaitlistOffer.registration_id == Registration.id).where(
                Registration.event_id == event_id,
                WaitlistOffer.status == WaitlistOfferStatus.PENDING.value,
            )
        ).all()
        for offer in offers:
            offer.status = WaitlistOfferStatus.CANCELLED.value
        return True
