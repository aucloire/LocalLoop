"""Read-only, account-scoped views for participant and organizer screens."""
from datetime import UTC, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Path
from fastapi.responses import JSONResponse
from pydantic import BaseModel, field_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.api.auth import ApiError, require_organizer_account
from app.api.events import get_sessions
from app.api.participation import error_response, require_participant_account
from app.domain.models import AttendanceRecord, Event, Reconfirmation, Registration, User, WaitlistOffer
from app.infrastructure.auth import Principal

router = APIRouter(tags=["Read Models"])


class MyRegistration(BaseModel):
    id: int
    event_id: int
    event_title: str
    event_status: Literal["draft", "published", "cancelled"]
    event_starts_at: datetime | None
    event_ends_at: datetime | None
    event_location: str | None
    status: Literal["confirmed", "waitlisted", "cancelled"]
    registered_at: datetime
    reconfirmation_intent: Literal["attending", "not_attending", "unsure"] | None
    checked_in_at: datetime | None

    @field_validator("registered_at", "checked_in_at", "event_starts_at", "event_ends_at")
    @classmethod
    def to_utc(cls, v: datetime | None) -> datetime | None:
        return v.replace(tzinfo=UTC) if v is not None and v.tzinfo is None else v


class MyRegistrationsResponse(BaseModel):
    items: list[MyRegistration]


def registration_row(session: Session, registration: Registration) -> MyRegistration:
    event = session.get(Event, registration.event_id)
    reconfirmation = session.scalar(select(Reconfirmation).where(Reconfirmation.registration_id == registration.id))
    checked_in = session.scalar(select(AttendanceRecord.checked_in_at).where(AttendanceRecord.registration_id == registration.id))
    return MyRegistration(
        id=registration.id, event_id=registration.event_id, event_title=event.title,
        event_status=event.status, event_starts_at=event.starts_at,
        event_ends_at=event.ends_at, event_location=event.location,
        status=registration.status,
        registered_at=registration.created_at, reconfirmation_intent=(reconfirmation.intent if reconfirmation else None),
        checked_in_at=checked_in,
    )


@router.get("/api/registrations/me", response_model=MyRegistrationsResponse,
            operation_id="list_my_registrations", responses={401: {"model": ApiError}, 403: {"model": ApiError}})
def list_my_registrations(
    participant: Annotated[Principal, Depends(require_participant_account)],
    sessions: Annotated[sessionmaker[Session], Depends(get_sessions)],
) -> MyRegistrationsResponse:
    with sessions() as session:
        registrations = session.scalars(select(Registration).where(
            Registration.participant_id == participant.user_id
        ).order_by(Registration.created_at.desc(), Registration.id.desc())).all()
        return MyRegistrationsResponse(items=[registration_row(session, item) for item in registrations])


@router.get("/api/registrations/me/{registration_id}", response_model=MyRegistration,
            operation_id="get_my_registration", responses={401: {"model": ApiError}, 403: {"model": ApiError}, 404: {"model": ApiError}})
def get_my_registration(
    registration_id: Annotated[int, Path(ge=1)],
    participant: Annotated[Principal, Depends(require_participant_account)],
    sessions: Annotated[sessionmaker[Session], Depends(get_sessions)],
) -> MyRegistration | JSONResponse:
    with sessions() as session:
        registration = session.get(Registration, registration_id)
        if registration is None or registration.participant_id != participant.user_id:
            return error_response(404, "REGISTRATION_NOT_FOUND", "Registration not found")
        return registration_row(session, registration)


class OrganizerEvent(BaseModel):
    id: int
    title: str
    status: Literal["draft", "published", "cancelled"]
    capacity: int
    waitlist_enabled: bool
    category: str | None
    description: str | None
    poster_file: str | None
    poster_focus_x: float
    poster_focus_y: float
    poster_zoom: float
    registration_opens_at: datetime | None
    registration_closes_at: datetime | None
    cancellation_reason: str | None
    event_format: Literal["in_person", "online"] | None
    starts_at: datetime | None
    ends_at: datetime | None
    location: str | None
    latitude: float | None
    longitude: float | None
    venue_type: Literal["indoor", "outdoor", "mixed", "unknown"] | None
    courtslot_facility_id: str | None = None

    @field_validator("starts_at", "ends_at", "registration_opens_at", "registration_closes_at")
    @classmethod
    def utc(cls, value: datetime | None) -> datetime | None:
        return value.replace(tzinfo=UTC) if value is not None and value.tzinfo is None else value


class OrganizerEventsResponse(BaseModel):
    items: list[OrganizerEvent]


@router.get("/api/organizer/events", response_model=OrganizerEventsResponse,
            operation_id="list_organizer_events", responses={401: {"model": ApiError}, 403: {"model": ApiError}})
def list_organizer_events(
    organizer: Annotated[Principal, Depends(require_organizer_account)],
    sessions: Annotated[sessionmaker[Session], Depends(get_sessions)],
) -> OrganizerEventsResponse:
    with sessions() as session:
        owned = session.scalars(select(Event).where(Event.organizer_id == organizer.user_id).order_by(Event.id.desc())).all()
        return OrganizerEventsResponse(items=[OrganizerEvent.model_validate(event, from_attributes=True) for event in owned])


@router.get("/api/organizer/events/{event_id}", response_model=OrganizerEvent,
            operation_id="get_organizer_event", responses={401: {"model": ApiError}, 403: {"model": ApiError}, 404: {"model": ApiError}})
def get_organizer_event(
    event_id: Annotated[int, Path(ge=1)],
    organizer: Annotated[Principal, Depends(require_organizer_account)],
    sessions: Annotated[sessionmaker[Session], Depends(get_sessions)],
) -> OrganizerEvent | JSONResponse:
    with sessions() as session:
        event = owned_event(session, event_id, organizer)
        if isinstance(event, JSONResponse):
            return event
        return OrganizerEvent.model_validate(event, from_attributes=True)


class ParticipantRosterItem(BaseModel):
    registration_id: int
    participant_id: str
    full_name: str | None
    status: Literal["confirmed", "waitlisted", "cancelled"]
    registered_at: datetime
    reconfirmation_intent: Literal["attending", "not_attending", "unsure"] | None
    checked_in_at: datetime | None

    @field_validator("registered_at", "checked_in_at")
    @classmethod
    def utc(cls, v: datetime | None) -> datetime | None:
        return v.replace(tzinfo=UTC) if v is not None and v.tzinfo is None else v


class ParticipantRosterResponse(BaseModel):
    items: list[ParticipantRosterItem]


class ParticipationSummary(BaseModel):
    event_id: int
    capacity: int
    confirmed: int
    waitlisted: int
    cancelled: int
    pending_offers: int
    checked_in: int
    reconfirmed_attending: int
    reconfirmed_not_attending: int
    reconfirmed_unsure: int
    reconfirmation_unanswered: int


def owned_event(session: Session, event_id: int, organizer: Principal) -> Event | JSONResponse:
    event = session.get(Event, event_id)
    if event is None:
        return error_response(404, "EVENT_NOT_FOUND", "Event not found")
    if event.organizer_id != organizer.user_id:
        return error_response(403, "FORBIDDEN", "Only the event organizer can view participants")
    return event


@router.get("/api/events/{event_id}/participants", response_model=ParticipantRosterResponse,
            operation_id="list_event_participants", responses={401: {"model": ApiError}, 403: {"model": ApiError}, 404: {"model": ApiError}})
def list_event_participants(
    event_id: Annotated[int, Path(ge=1)],
    organizer: Annotated[Principal, Depends(require_organizer_account)],
    sessions: Annotated[sessionmaker[Session], Depends(get_sessions)],
) -> ParticipantRosterResponse | JSONResponse:
    with sessions() as session:
        event = owned_event(session, event_id, organizer)
        if isinstance(event, JSONResponse):
            return event
        rows = session.execute(select(Registration, User.full_name, Reconfirmation.intent, AttendanceRecord.checked_in_at)
            .outerjoin(User, User.id == Registration.participant_id)
            .outerjoin(Reconfirmation, Reconfirmation.registration_id == Registration.id)
            .outerjoin(AttendanceRecord, AttendanceRecord.registration_id == Registration.id)
            .where(Registration.event_id == event_id).order_by(Registration.id)).all()
        return ParticipantRosterResponse(items=[ParticipantRosterItem(
            registration_id=reg.id, participant_id=reg.participant_id, full_name=name,
            status=reg.status, registered_at=reg.created_at, reconfirmation_intent=intent,
            checked_in_at=checked,
        ) for reg, name, intent, checked in rows])


def count(session: Session, statement) -> int:
    return session.scalar(statement) or 0


def get_event_summary(session: Session, event: Event) -> ParticipationSummary:
    statuses = dict(session.execute(select(Registration.status, func.count(Registration.id)).where(
        Registration.event_id == event.id).group_by(Registration.status)).all())
    pending = count(session, select(func.count(WaitlistOffer.id)).join(
        Registration, WaitlistOffer.registration_id == Registration.id
    ).where(Registration.event_id == event.id, Registration.status == "waitlisted",
            WaitlistOffer.status == "pending", WaitlistOffer.expires_at > datetime.now(UTC).replace(tzinfo=None)))
    checked = count(session, select(func.count(AttendanceRecord.id)).where(AttendanceRecord.event_id == event.id))
    reconfirmed = dict(session.execute(select(Reconfirmation.intent, func.count(Reconfirmation.id)).join(
        Registration, Reconfirmation.registration_id == Registration.id
    ).where(Registration.event_id == event.id, Registration.status == "confirmed").group_by(Reconfirmation.intent)).all())
    confirmed = statuses.get("confirmed", 0)
    return ParticipationSummary(
        event_id=event.id, capacity=event.capacity,
        confirmed=confirmed, waitlisted=statuses.get("waitlisted", 0),
        cancelled=statuses.get("cancelled", 0), pending_offers=pending,
        checked_in=checked, reconfirmed_attending=reconfirmed.get("attending", 0),
        reconfirmed_not_attending=reconfirmed.get("not_attending", 0),
        reconfirmed_unsure=reconfirmed.get("unsure", 0),
        reconfirmation_unanswered=confirmed-sum(reconfirmed.values()),
    )


@router.get("/api/events/{event_id}/participation-summary", response_model=ParticipationSummary,
            operation_id="get_event_participation_summary", responses={401: {"model": ApiError}, 403: {"model": ApiError}, 404: {"model": ApiError}})
def event_participation_summary(
    event_id: Annotated[int, Path(ge=1)],
    organizer: Annotated[Principal, Depends(require_organizer_account)],
    sessions: Annotated[sessionmaker[Session], Depends(get_sessions)],
) -> ParticipationSummary | JSONResponse:
    with sessions() as session:
        event = owned_event(session, event_id, organizer)
        if isinstance(event, JSONResponse):
            return event
        return get_event_summary(session, event)


class OrganizerDashboard(BaseModel):
    event_count: int
    draft_events: int
    published_events: int
    cancelled_events: int
    confirmed_registrations: int
    waitlisted_registrations: int
    checked_in: int


@router.get("/api/organizer/dashboard", response_model=OrganizerDashboard,
            operation_id="get_organizer_dashboard", responses={401: {"model": ApiError}, 403: {"model": ApiError}})
def organizer_dashboard(
    organizer: Annotated[Principal, Depends(require_organizer_account)],
    sessions: Annotated[sessionmaker[Session], Depends(get_sessions)],
) -> OrganizerDashboard:
    with sessions() as session:
        events = session.scalars(select(Event).where(Event.organizer_id == organizer.user_id)).all()
        ids = [event.id for event in events]
        status_counts = {name: sum(e.status == name for e in events) for name in ("draft", "published", "cancelled")}
        if ids:
            reg_counts = dict(session.execute(select(Registration.status, func.count(Registration.id))
                .where(Registration.event_id.in_(ids)).group_by(Registration.status)).all())
            checked = count(session, select(func.count(AttendanceRecord.id)).where(AttendanceRecord.event_id.in_(ids)))
        else:
            reg_counts, checked = {}, 0
        return OrganizerDashboard(event_count=len(events), draft_events=status_counts["draft"],
            published_events=status_counts["published"], cancelled_events=status_counts["cancelled"],
            confirmed_registrations=reg_counts.get("confirmed", 0),
            waitlisted_registrations=reg_counts.get("waitlisted", 0), checked_in=checked)
