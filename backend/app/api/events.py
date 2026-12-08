"""Public published-event catalog; all timestamps are returned in UTC."""
from datetime import UTC, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Path, Query, Request
from fastapi.responses import JSONResponse
from pydantic import AwareDatetime, BaseModel, ConfigDict, field_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.domain.models import Event, EventStatus

router = APIRouter(tags=["Events"])


class EventSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    capacity: int
    waitlist_enabled: bool
    status: Literal["published"]
    category: str | None = None
    description: str | None = None
    poster_file: str | None = None
    poster_focus_x: float = 0.5
    poster_focus_y: float = 0.5
    poster_zoom: float = 1.0
    event_format: Literal["in_person", "online"] | None = None
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    location: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    venue_type: Literal["indoor", "outdoor", "mixed", "unknown"] | None = None
    courtslot_facility_id: str | None = None
    registration_opens_at: datetime | None = None
    registration_closes_at: datetime | None = None

    @field_validator("starts_at", "ends_at", "registration_opens_at", "registration_closes_at")
    @classmethod
    def serialize_utc(cls, value: datetime | None) -> datetime | None:
        if value is not None and value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value


class EventListResponse(BaseModel):
    items: list[EventSummary]


class ApiError(BaseModel):
    code: str
    message: str


def get_sessions(request: Request) -> sessionmaker[Session]:
    return request.app.state.sessions


@router.get(
    "/api/events", response_model=EventListResponse, response_model_exclude_none=True,
    response_model_exclude_defaults=True,
    operation_id="list_events",
)
def list_events(
    sessions: Annotated[sessionmaker[Session], Depends(get_sessions)],
    q: Annotated[str | None, Query(max_length=100)] = None,
    category: Annotated[str | None, Query(max_length=64)] = None,
    event_format: Literal["in_person", "online"] | None = None,
    location: Annotated[str | None, Query(max_length=100)] = None,
    starts_from: AwareDatetime | None = None,
    starts_before: AwareDatetime | None = None,
) -> EventListResponse:
    query = select(Event).where(Event.status == EventStatus.PUBLISHED.value)
    if q and q.strip():
        needle = q.strip().casefold()
        query = query.where(
            func.lower(Event.title).contains(needle, autoescape=True) |
            func.lower(func.coalesce(Event.description, "")).contains(needle, autoescape=True)
        )
    if category and category.strip():
        query = query.where(func.lower(Event.category) == category.strip().casefold())
    if event_format is not None:
        query = query.where(Event.event_format == event_format)
    if location and location.strip():
        query = query.where(func.lower(Event.location).contains(location.strip().casefold(), autoescape=True))
    if starts_from is not None:
        query = query.where(Event.starts_at >= starts_from.astimezone(UTC).replace(tzinfo=None))
    if starts_before is not None:
        query = query.where(Event.starts_at < starts_before.astimezone(UTC).replace(tzinfo=None))
    with sessions() as session:
        events = session.scalars(query.order_by(Event.id)).all()
        return EventListResponse(items=[EventSummary.model_validate(event) for event in events])


@router.get(
    "/api/events/{event_id}",
    response_model=EventSummary, response_model_exclude_none=True,
    response_model_exclude_defaults=True,
    responses={404: {"model": ApiError}}, operation_id="get_event",
)
def get_event(
    event_id: Annotated[int, Path(ge=1)],
    sessions: Annotated[sessionmaker[Session], Depends(get_sessions)],
) -> EventSummary | JSONResponse:
    with sessions() as session:
        event = session.get(Event, event_id)
        if event is None or event.status != EventStatus.PUBLISHED.value:
            return JSONResponse(status_code=404, content={"code": "EVENT_NOT_FOUND", "message": "Event not found"})
        return EventSummary.model_validate(event)
