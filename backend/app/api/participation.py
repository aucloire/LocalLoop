from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Path
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy.orm import Session, sessionmaker

from app.api.auth import ApiError, AuthError, get_current_principal
from app.api.events import get_sessions
from app.application.audience import InvalidInterestAnswers, revoke_interest_consent
from app.application.reconfirmations import (
    ReconfirmationUnavailable,
    respond_to_reconfirmation,
)
from app.application.registrations import (
    DuplicateRegistration,
    EventFull,
    EventNotFound,
    RegistrationClosed,
    RegistrationNotFound,
    cancel_registration,
    register_participant,
)
from app.application.waitlist_offers import (
    WaitlistOfferExpired,
    WaitlistOfferNotFound,
    WaitlistOfferUnavailable,
    accept_waitlist_offer,
    list_pending_waitlist_offers,
)
from app.domain.models import Registration, User
from app.infrastructure.auth import Principal, UserRole

router = APIRouter(tags=["Participation"])


class InterestAnswer(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question_id: int = Field(ge=1)
    answer: str = Field(min_length=1, max_length=80)


class RegistrationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    join_waitlist: bool = False
    interest_consent: bool = False
    interest_answers: list[InterestAnswer] = Field(default_factory=list, max_length=3)

    @model_validator(mode="after")
    def require_explicit_consent(self) -> "RegistrationRequest":
        if self.interest_answers and not self.interest_consent:
            raise ValueError("Explicit interest_consent is required to submit optional answers")
        return self


class RegistrationResult(BaseModel):
    id: int
    event_id: int
    status: Literal["confirmed", "waitlisted"]


class ReconfirmationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    intent: Literal["attending", "not_attending", "unsure"]


class ReconfirmationResult(BaseModel):
    intent: Literal["attending", "not_attending", "unsure"]
    changed: bool


class OfferAcceptanceResult(BaseModel):
    accepted: bool


class PendingWaitlistOfferResult(BaseModel):
    id: int
    event_id: int
    status: Literal["pending"] = "pending"
    expires_at: datetime


class PendingWaitlistOffersResponse(BaseModel):
    items: list[PendingWaitlistOfferResult]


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
        422: {"model": ApiError},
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
            interest_answers=[(item.question_id, item.answer) for item in body.interest_answers],
            interest_consent=body.interest_consent,
        )
    except InvalidInterestAnswers:
        return error_response(422, "INVALID_INTEREST_ANSWERS", "Invalid interest question or option")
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


@router.patch(
    "/api/events/{event_id}/reconfirmation/me",
    response_model=ReconfirmationResult,
    operation_id="reconfirm_my_attendance",
    responses={
        401: {"model": ApiError},
        403: {"model": ApiError},
        404: {"model": ApiError},
        409: {"model": ApiError},
    },
)
def reconfirm_my_attendance(
    event_id: Annotated[int, Path(ge=1)],
    body: ReconfirmationRequest,
    participant: Annotated[Principal, Depends(require_participant_account)],
    sessions: Annotated[sessionmaker[Session], Depends(get_sessions)],
) -> ReconfirmationResult | JSONResponse:
    try:
        changed = respond_to_reconfirmation(
            sessions, event_id, participant.user_id, body.intent
        )
    except EventNotFound:
        return error_response(404, "EVENT_NOT_FOUND", "Event not found")
    except ReconfirmationUnavailable:
        return error_response(
            409, "RECONFIRMATION_UNAVAILABLE", "A published event and confirmed registration are required"
        )
    return ReconfirmationResult(intent=body.intent, changed=changed)


@router.get(
    "/api/waitlist-offers/me",
    response_model=PendingWaitlistOffersResponse,
    operation_id="list_my_waitlist_offers",
    responses={401: {"model": ApiError}, 403: {"model": ApiError}},
)
def list_my_waitlist_offers(
    participant: Annotated[Principal, Depends(require_participant_account)],
    sessions: Annotated[sessionmaker[Session], Depends(get_sessions)],
) -> PendingWaitlistOffersResponse:
    offers = list_pending_waitlist_offers(sessions, participant.user_id)
    return PendingWaitlistOffersResponse(
        items=[
            PendingWaitlistOfferResult(
                id=offer.id,
                event_id=offer.event_id,
                expires_at=offer.expires_at,
            )
            for offer in offers
        ]
    )


@router.post(
    "/api/waitlist-offers/{offer_id}/accept",
    response_model=OfferAcceptanceResult,
    operation_id="accept_my_waitlist_offer",
    responses={
        401: {"model": ApiError},
        403: {"model": ApiError},
        404: {"model": ApiError},
        409: {"model": ApiError},
    },
)
def accept_my_waitlist_offer(
    offer_id: Annotated[int, Path(ge=1)],
    participant: Annotated[Principal, Depends(require_participant_account)],
    sessions: Annotated[sessionmaker[Session], Depends(get_sessions)],
) -> OfferAcceptanceResult | JSONResponse:
    try:
        accepted = accept_waitlist_offer(sessions, offer_id, participant.user_id)
    except WaitlistOfferNotFound:
        return error_response(404, "OFFER_NOT_FOUND", "Waitlist offer not found")
    except WaitlistOfferExpired:
        return error_response(409, "OFFER_EXPIRED", "Waitlist offer has expired")
    except WaitlistOfferUnavailable:
        return error_response(409, "OFFER_UNAVAILABLE", "Waitlist offer is not active")
    return OfferAcceptanceResult(accepted=accepted)


@router.delete(
    "/api/registrations/me/{registration_id}/interest-answers",
    status_code=204,
    operation_id="revoke_interest_answers",
    responses={401: {"model": ApiError}, 403: {"model": ApiError}, 404: {"model": ApiError}},
)
def delete_my_interest_answers(
    registration_id: Annotated[int, Path(ge=1)],
    participant: Annotated[Principal, Depends(require_participant_account)],
    sessions: Annotated[sessionmaker[Session], Depends(get_sessions)],
) -> Response:
    result = revoke_interest_consent(sessions, registration_id, participant.user_id)
    if result is None:
        return error_response(404, "REGISTRATION_NOT_FOUND", "Registration not found")
    return Response(status_code=204)
