from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Path
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session, sessionmaker

from app.api.auth import ApiError, AuthError, get_current_principal
from app.api.events import get_sessions
from app.application.registrations import (
    DuplicateRegistration,
    EventFull,
    EventNotFound,
    RegistrationClosed,
    RegistrationNotFound,
    cancel_registration,
    register_participant,
)
from app.domain.models import Registration, User
from app.infrastructure.auth import Principal, UserRole

router = APIRouter(tags=["Participation"])


class RegistrationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    join_waitlist: bool = False


class RegistrationResult(BaseModel):
    id: int
    event_id: int
    status: Literal["confirmed", "waitlisted"]


def require_participant_account(
    principal: Annotated[Principal, Depends(get_current_principal)],
    sessions: Annotated[sessionmaker[Session], Depends(get_sessions)],
) -> Principal:
    with sessions() as session:
        account = session.get(User, principal.user_id)
        if account is None or account.role != principal.role.value:
            raise AuthError(401, "UNAUTHORIZED", "Invalid or expired access token")
    if principal.role != UserRole.PARTICIPANT:
        raise AuthError(403, "FORBIDDEN", "Participant role is required")
    return principal


def error_response(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(status_code=status, content={"code": code, "message": message})


@router.post(
    "/api/events/{event_id}/registrations",
    status_code=201,
    response_model=RegistrationResult,
    operation_id="create_registration",
    responses={
        401: {"model": ApiError},
        403: {"model": ApiError},
        404: {"model": ApiError},
        409: {"model": ApiError},
    },
)
def create_registration(
    event_id: Annotated[int, Path(ge=1)],
    body: RegistrationRequest,
    participant: Annotated[Principal, Depends(require_participant_account)],
    sessions: Annotated[sessionmaker[Session], Depends(get_sessions)],
) -> RegistrationResult | JSONResponse:
    try:
        registration_id = register_participant(
            sessions,
            event_id,
            participant.user_id,
            join_waitlist=body.join_waitlist,
        )
    except EventNotFound:
        return error_response(404, "EVENT_NOT_FOUND", "Event not found")
    except RegistrationClosed:
        return error_response(409, "REGISTRATION_CLOSED", "Event is not published")
    except DuplicateRegistration:
        return error_response(409, "DUPLICATE_REGISTRATION", "Already registered for this event")
    except EventFull:
        return error_response(409, "EVENT_FULL", "Event has no directly available seats")

    with sessions() as session:
        registration = session.get(Registration, registration_id)
        return RegistrationResult(
            id=registration.id,
            event_id=registration.event_id,
            status=registration.status,
        )


@router.delete(
    "/api/events/{event_id}/registrations/me",
    status_code=204,
    operation_id="cancel_my_registration",
    responses={
        401: {"model": ApiError},
        403: {"model": ApiError},
        404: {"model": ApiError},
    },
)
def cancel_my_registration(
    event_id: Annotated[int, Path(ge=1)],
    participant: Annotated[Principal, Depends(require_participant_account)],
    sessions: Annotated[sessionmaker[Session], Depends(get_sessions)],
) -> Response:
    try:
        cancel_registration(sessions, event_id, participant.user_id)
    except EventNotFound:
        return error_response(404, "EVENT_NOT_FOUND", "Event not found")
    except RegistrationNotFound:
        return error_response(404, "REGISTRATION_NOT_FOUND", "Registration not found")
    return Response(status_code=204)
