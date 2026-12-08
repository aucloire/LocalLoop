from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Path
from fastapi.responses import JSONResponse
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator
from sqlalchemy.orm import Session, sessionmaker

from app.api.auth import ApiError, require_organizer_account
from app.api.events import get_sessions
from app.api.participation import error_response
from app.application.checkins import CheckInForbidden, CheckInUnavailable, check_in_participant
from app.application.events import (
    EventForbidden,
    EventNotFound,
    EventNotPublishable,
    EventNotEditable,
    cancel_event,
    update_event_draft,
    update_published_event,
    create_event_draft,
    publish_event,
)
from app.application.registrations import EventNotFound as RegistrationEventNotFound
from app.infrastructure.auth import Principal

router = APIRouter(tags=["Events"])


class EventDraftRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=200)
    capacity: int = Field(ge=1)
    waitlist_enabled: bool = False
    event_format: Literal["in_person", "online"] | None = None
    starts_at: AwareDatetime | None = None
    ends_at: AwareDatetime | None = None
    location: str | None = Field(default=None, max_length=240)
    latitude: float | None = Field(default=None, ge=-90, le=90, allow_inf_nan=False)
    longitude: float | None = Field(default=None, ge=-180, le=180, allow_inf_nan=False)
    venue_type: Literal["indoor", "outdoor", "mixed", "unknown"] | None = None
    courtslot_facility_id: str | None = Field(default=None, min_length=1, max_length=128)
    category: str | None = Field(default=None, max_length=64)
    description: str | None = Field(default=None, max_length=2000)
    registration_opens_at: AwareDatetime | None = None
    registration_closes_at: AwareDatetime | None = None

    @field_validator("title")
    @classmethod
    def nonblank_title(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("title cannot be blank")
        return value.strip()


class EventUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, min_length=1, max_length=200)
    capacity: int | None = Field(default=None, ge=1)
    waitlist_enabled: bool | None = None
    event_format: Literal["in_person", "online"] | None = None
    starts_at: AwareDatetime | None = None
    ends_at: AwareDatetime | None = None
    location: str | None = Field(default=None, max_length=240)
    latitude: float | None = Field(default=None, ge=-90, le=90, allow_inf_nan=False)
    longitude: float | None = Field(default=None, ge=-180, le=180, allow_inf_nan=False)
    venue_type: Literal["indoor", "outdoor", "mixed", "unknown"] | None = None
    courtslot_facility_id: str | None = Field(default=None, min_length=1, max_length=128)
    category: str | None = Field(default=None, max_length=64)
    description: str | None = Field(default=None, max_length=2000)
    registration_opens_at: AwareDatetime | None = None
    registration_closes_at: AwareDatetime | None = None

    @field_validator("title")
    @classmethod
    def nonblank_title(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            raise ValueError("title cannot be blank")
        return value

class EventUpdateResult(BaseModel):
    status: Literal["draft"] = "draft"


class EventCancellationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(min_length=1, max_length=500)

    @field_validator("reason")
    @classmethod
    def nonblank_reason(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("reason cannot be blank")
        return value.strip()


class EventCancellationResult(BaseModel):
    status: Literal["cancelled"] = "cancelled"
    changed: bool


class EventDraftResult(BaseModel):
    id: int
    status: Literal["draft"] = "draft"


class EventPublicationResult(BaseModel):
    status: Literal["published"] = "published"
    changed: bool


class CheckInRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    participant_id: str = Field(min_length=1, max_length=64)

    @field_validator("participant_id")
    @classmethod
    def nonblank_participant(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("participant_id cannot be blank")
        return value


class CheckInResult(BaseModel):
    checked_in: bool


@router.post(
    "/api/events",
    status_code=201,
    response_model=EventDraftResult,
    operation_id="create_event_draft",
    responses={401: {"model": ApiError}, 403: {"model": ApiError}, 409: {"model": ApiError}},
)
def create_organizer_event(
    body: EventDraftRequest,
    organizer: Annotated[Principal, Depends(require_organizer_account)],
    sessions: Annotated[sessionmaker[Session], Depends(get_sessions)],
) -> EventDraftResult | JSONResponse:
    try:
        event_id = create_event_draft(
            sessions,
            organizer_id=organizer.user_id,
            title=body.title,
            capacity=body.capacity,
            waitlist_enabled=body.waitlist_enabled,
            event_format=body.event_format,
            starts_at=body.starts_at,
            ends_at=body.ends_at,
            location=body.location,
            latitude=body.latitude,
            longitude=body.longitude,
            venue_type=body.venue_type,
            courtslot_facility_id=body.courtslot_facility_id,
            category=body.category,
            description=body.description,
            registration_opens_at=body.registration_opens_at,
            registration_closes_at=body.registration_closes_at,
        )
    except ValueError:
        return error_response(409, "EVENT_INVALID", "Event coordinates and fields are invalid")
    return EventDraftResult(id=event_id)


@router.post(
    "/api/events/{event_id}/publish",
    response_model=EventPublicationResult,
    operation_id="publish_event",
    responses={
        401: {"model": ApiError},
        403: {"model": ApiError},
        404: {"model": ApiError},
        409: {"model": ApiError},
    },
)
def publish_organizer_event(
    event_id: Annotated[int, Path(ge=1)],
    organizer: Annotated[Principal, Depends(require_organizer_account)],
    sessions: Annotated[sessionmaker[Session], Depends(get_sessions)],
) -> EventPublicationResult | JSONResponse:
    try:
        changed = publish_event(sessions, event_id, organizer.user_id)
    except EventNotFound:
        return error_response(404, "EVENT_NOT_FOUND", "Event not found")
    except EventForbidden:
        return error_response(403, "FORBIDDEN", "Only the event organizer can publish")
    except EventNotPublishable:
        return error_response(409, "EVENT_NOT_PUBLISHABLE", "Event is not ready to publish")
    return EventPublicationResult(changed=changed)


@router.post(
    "/api/events/{event_id}/checkins",
    response_model=CheckInResult,
    operation_id="check_in_participant",
    responses={
        401: {"model": ApiError},
        403: {"model": ApiError},
        404: {"model": ApiError},
        409: {"model": ApiError},
    },
)
def check_in_event_participant(
    event_id: Annotated[int, Path(ge=1)],
    body: CheckInRequest,
    organizer: Annotated[Principal, Depends(require_organizer_account)],
    sessions: Annotated[sessionmaker[Session], Depends(get_sessions)],
) -> CheckInResult | JSONResponse:
    try:
        checked_in = check_in_participant(
            sessions, event_id, body.participant_id, organizer.user_id
        )
    except RegistrationEventNotFound:
        return error_response(404, "EVENT_NOT_FOUND", "Event not found")
    except CheckInForbidden:
        return error_response(403, "FORBIDDEN", "Only the event organizer can check in")
    except CheckInUnavailable:
        return error_response(409, "CHECKIN_UNAVAILABLE", "A published event and confirmed registration are required")
    return CheckInResult(checked_in=checked_in)


class PublishedEventUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, min_length=1, max_length=200)
    category: str | None = Field(default=None, max_length=64)
    description: str | None = Field(default=None, max_length=2000)
    starts_at: AwareDatetime | None = None
    ends_at: AwareDatetime | None = None
    location: str | None = Field(default=None, max_length=240)
    latitude: float | None = Field(default=None, ge=-90, le=90, allow_inf_nan=False)
    longitude: float | None = Field(default=None, ge=-180, le=180, allow_inf_nan=False)
    venue_type: Literal["indoor", "outdoor", "mixed", "unknown"] | None = None
    courtslot_facility_id: str | None = Field(default=None, min_length=1, max_length=128)

    @field_validator("title")
    @classmethod
    def title_not_blank(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            raise ValueError("Title cannot be blank")
        return value


class PublishedEventUpdateResult(BaseModel):
    changed: bool
    participants_notified: int


@router.patch(
    "/api/events/{event_id}/published", response_model=PublishedEventUpdateResult,
    operation_id="update_published_event", responses={
        401: {"model": ApiError}, 403: {"model": ApiError},
        404: {"model": ApiError}, 409: {"model": ApiError},
    },
)
def change_published_event(
    event_id: Annotated[int, Path(ge=1)], body: PublishedEventUpdateRequest,
    organizer: Annotated[Principal, Depends(require_organizer_account)],
    sessions: Annotated[sessionmaker[Session], Depends(get_sessions)],
) -> PublishedEventUpdateResult | JSONResponse:
    try:
        changed, notified = update_published_event(
            sessions, event_id, organizer.user_id, **body.model_dump(exclude_unset=True),
        )
    except EventNotFound:
        return error_response(404, "EVENT_NOT_FOUND", "Event not found")
    except EventForbidden:
        return error_response(403, "FORBIDDEN", "Only the event organizer can edit")
    except EventNotEditable as exc:
        return error_response(409, "EVENT_NOT_EDITABLE", str(exc))
    except ValueError as exc:
        return error_response(409, "EVENT_INVALID", str(exc))
    return PublishedEventUpdateResult(changed=changed, participants_notified=notified)


@router.patch(
    "/api/events/{event_id}", response_model=EventUpdateResult,
    operation_id="update_event_draft", responses={
        401: {"model": ApiError}, 403: {"model": ApiError},
        404: {"model": ApiError}, 409: {"model": ApiError},
    },
)
def update_organizer_event(
    event_id: Annotated[int, Path(ge=1)], body: EventUpdateRequest,
    organizer: Annotated[Principal, Depends(require_organizer_account)],
    sessions: Annotated[sessionmaker[Session], Depends(get_sessions)],
) -> EventUpdateResult | JSONResponse:
    changes = body.model_dump(exclude_unset=True)
    if any(changes.get(name, "sentinel") is None for name in ("title", "capacity", "waitlist_enabled")):
        return error_response(409, "EVENT_INVALID", "Required event fields cannot be cleared")
    try:
        update_event_draft(sessions, event_id, organizer.user_id, **changes)
    except EventNotFound:
        return error_response(404, "EVENT_NOT_FOUND", "Event not found")
    except EventForbidden:
        return error_response(403, "FORBIDDEN", "Only the event organizer can update")
    except EventNotEditable:
        return error_response(409, "EVENT_NOT_EDITABLE", "Only draft events can be edited")
    except ValueError:
        return error_response(409, "EVENT_INVALID", "Event coordinates and fields are invalid")
    return EventUpdateResult()


@router.post(
    "/api/events/{event_id}/cancel", response_model=EventCancellationResult,
    operation_id="cancel_event", responses={
        401: {"model": ApiError}, 403: {"model": ApiError},
        404: {"model": ApiError}, 409: {"model": ApiError},
    },
)
def cancel_organizer_event(
    event_id: Annotated[int, Path(ge=1)], body: EventCancellationRequest,
    organizer: Annotated[Principal, Depends(require_organizer_account)],
    sessions: Annotated[sessionmaker[Session], Depends(get_sessions)],
) -> EventCancellationResult | JSONResponse:
    try:
        changed = cancel_event(sessions, event_id, organizer.user_id, body.reason)
    except EventNotFound:
        return error_response(404, "EVENT_NOT_FOUND", "Event not found")
    except EventForbidden:
        return error_response(403, "FORBIDDEN", "Only the event organizer can cancel")
    return EventCancellationResult(changed=changed)
