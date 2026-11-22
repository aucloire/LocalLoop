"""Account-private notification inbox and organizer reconfirmation reminders."""
from datetime import UTC, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Path, Query, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, field_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.api.auth import ApiError, AuthError, get_current_principal, require_organizer_account
from app.api.events import get_sessions
from app.api.participation import error_response
from app.application.notifications import enqueue, timestamp_utc
from app.domain.models import Event, EventStatus, Notification, Reconfirmation, Registration, User
from app.infrastructure.auth import Principal

router = APIRouter(tags=["Notifications"])

NotificationKind = Literal[
    "registration_confirmed", "registration_waitlisted", "seat_offer",
    "offer_accepted", "event_cancelled", "checked_in", "reconfirmation_reminder",
    "event_updated",
]


class NotificationItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    event_id: int
    offer_id: int | None
    kind: NotificationKind
    title: str
    message: str
    created_at: datetime
    read_at: datetime | None

    @field_validator("created_at", "read_at")
    @classmethod
    def ensure_utc(cls, value: datetime | None) -> datetime | None:
        return value.replace(tzinfo=UTC) if value is not None and value.tzinfo is None else value


class NotificationList(BaseModel):
    items: list[NotificationItem]
    unread_count: int


class ReminderResult(BaseModel):
    eligible: int
    created: int


def require_account(
    principal: Annotated[Principal, Depends(get_current_principal)],
    sessions: Annotated[sessionmaker[Session], Depends(get_sessions)],
) -> Principal:
    # JWT role and identity must still match an existing user account.
    with sessions() as session:
        user = session.get(User, principal.user_id)
        if user is None or user.role != principal.role.value:
            raise AuthError(401, "UNAUTHORIZED", "Invalid or expired access token")
    return principal


@router.get(
    "/api/notifications/me", response_model=NotificationList,
    operation_id="list_my_notifications",
    responses={401: {"model": ApiError}},
)
def list_my_notifications(
    principal: Annotated[Principal, Depends(require_account)],
    sessions: Annotated[sessionmaker[Session], Depends(get_sessions)],
    response: Response,
    unread_only: bool = False,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> NotificationList:
    response.headers["Cache-Control"] = "private, no-store"
    with sessions() as session:
        unread_count = session.scalar(
            select(func.count(Notification.id)).where(
                Notification.recipient_id == principal.user_id,
                Notification.read_at.is_(None),
            )
        ) or 0
        query = select(Notification).where(Notification.recipient_id == principal.user_id)
        if unread_only:
            query = query.where(Notification.read_at.is_(None))
        items = session.scalars(
            query.order_by(Notification.created_at.desc(), Notification.id.desc()).limit(limit)
        ).all()
        return NotificationList(items=[NotificationItem.model_validate(n) for n in items],
                                unread_count=unread_count)


@router.patch(
    "/api/notifications/me/{notification_id}/read", response_model=NotificationItem,
    operation_id="mark_my_notification_read",
    responses={401: {"model": ApiError}, 404: {"model": ApiError}},
)
def mark_my_notification_read(
    notification_id: Annotated[int, Path(ge=1)],
    principal: Annotated[Principal, Depends(require_account)],
    sessions: Annotated[sessionmaker[Session], Depends(get_sessions)],
    response: Response,
) -> NotificationItem | JSONResponse:
    response.headers["Cache-Control"] = "private, no-store"
    with sessions.begin() as session:
        session.connection().exec_driver_sql("BEGIN IMMEDIATE")
        notification = session.get(Notification, notification_id)
        if notification is None or notification.recipient_id != principal.user_id:
            return error_response(404, "NOTIFICATION_NOT_FOUND", "Notification not found")
        if notification.read_at is None:
            notification.read_at = timestamp_utc(datetime.now(UTC))
        session.flush()
        return NotificationItem.model_validate(notification)


@router.post(
    "/api/events/{event_id}/reconfirmation-reminders", response_model=ReminderResult,
    operation_id="send_reconfirmation_reminders",
    responses={401: {"model": ApiError}, 403: {"model": ApiError},
               404: {"model": ApiError}, 409: {"model": ApiError}},
)
def send_reconfirmation_reminders(
    event_id: Annotated[int, Path(ge=1)],
    organizer: Annotated[Principal, Depends(require_organizer_account)],
    sessions: Annotated[sessionmaker[Session], Depends(get_sessions)],
) -> ReminderResult | JSONResponse:
    """In-app reminders only; one per outstanding registration/event."""
    with sessions.begin() as session:
        session.connection().exec_driver_sql("BEGIN IMMEDIATE")
        event = session.get(Event, event_id)
        if event is None:
            return error_response(404, "EVENT_NOT_FOUND", "Event not found")
        if event.organizer_id != organizer.user_id:
            return error_response(403, "FORBIDDEN", "Only the event organizer can send reminders")
        if event.status != EventStatus.PUBLISHED.value:
            return error_response(409, "EVENT_NOT_ACTIVE", "Event is not published")
        if event.ends_at is not None and event.ends_at <= timestamp_utc(datetime.now(UTC)):
            return error_response(409, "EVENT_FINISHED", "Cannot remind participants of a finished event")
        has_response = select(Reconfirmation.id).where(
            Reconfirmation.registration_id == Registration.id
        ).exists()
        waiting = session.scalars(
            select(Registration).where(
                Registration.event_id == event_id,
                Registration.status == "confirmed",
                ~has_response,
            ).order_by(Registration.id)
        ).all()
        created = 0
        for registration in waiting:
            created += enqueue(
                session, recipient_id=registration.participant_id, event_id=event_id,
                kind="reconfirmation_reminder", title="Confirm your attendance",
                message=f"Please confirm whether you plan to attend {event.title}.",
                dedupe_key=f"reconfirmation-reminder:{event_id}:{registration.id}",
            )
        return ReminderResult(eligible=len(waiting), created=created)
