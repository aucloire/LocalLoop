from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Path, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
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


class EventListResponse(BaseModel):
    items: list[EventSummary]


class ApiError(BaseModel):
    code: str
    message: str


def get_sessions(request: Request) -> sessionmaker[Session]:
    return request.app.state.sessions


@router.get("/api/events", response_model=EventListResponse, operation_id="list_events")
def list_events(
    sessions: Annotated[sessionmaker[Session], Depends(get_sessions)],
) -> EventListResponse:
    with sessions() as session:
        events = session.scalars(
            select(Event)
            .where(Event.status == EventStatus.PUBLISHED.value)
            .order_by(Event.id)
        ).all()
        return EventListResponse(
            items=[EventSummary.model_validate(event) for event in events]
        )


@router.get(
    "/api/events/{event_id}",
    response_model=EventSummary,
    responses={404: {"model": ApiError}},
    operation_id="get_event",
)
def get_event(
    event_id: Annotated[int, Path(ge=1)],
    sessions: Annotated[sessionmaker[Session], Depends(get_sessions)],
) -> EventSummary | JSONResponse:
    with sessions() as session:
        event = session.get(Event, event_id)
        if event is None or event.status != EventStatus.PUBLISHED.value:
            return JSONResponse(
                status_code=404,
                content={"code": "EVENT_NOT_FOUND", "message": "Event not found"},
            )
        return EventSummary.model_validate(event)
