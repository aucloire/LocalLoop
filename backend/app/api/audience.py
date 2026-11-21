"""Read-only public interest questions and owner-only aggregate audience evidence."""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Path
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.api.auth import ApiError, require_organizer_account
from app.api.events import get_sessions
from app.api.participation import error_response
from app.application.audience import (
    InvalidInterestAnswers, QuestionLimitReached, QuestionUnavailable,
    add_question, audience_metrics, parse_options,
)
from app.domain.models import Event, EventStatus, InterestQuestion
from app.infrastructure.auth import Principal

router = APIRouter(tags=["Audience Insights"])


class InterestQuestionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    prompt: str = Field(min_length=1, max_length=240)
    options: list[str] = Field(min_length=2, max_length=6)

    @field_validator("prompt")
    @classmethod
    def clean_prompt(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Question cannot be blank")
        return value.strip()

    @field_validator("options")
    @classmethod
    def validate_options(cls, values: list[str]) -> list[str]:
        cleaned = [v.strip() for v in values]
        if any(not v or len(v) > 80 for v in cleaned):
            raise ValueError("Each option must be 1–80 characters")
        if len({v.casefold() for v in cleaned}) != len(cleaned):
            raise ValueError("Options must be distinct")
        return cleaned


class InterestQuestionItem(BaseModel):
    id: int
    event_id: int
    prompt: str
    options: list[str]


class InterestQuestionsResponse(BaseModel):
    items: list[InterestQuestionItem]


class InterestDistribution(BaseModel):
    question_id: int
    prompt: str
    suppressed: bool
    respondents: int | None
    option_counts: dict[str, int] | None


class RegistrationTrendPoint(BaseModel):
    date: str
    registrations: int


class AudienceSummary(BaseModel):
    event_id: int
    event_title: str
    event_status: Literal["draft", "published", "cancelled"]
    total_registrations: int
    confirmed: int
    waitlisted: int
    cancelled: int
    checked_in: int
    attendance_eligible: int
    attendance_rate_percent: float | None
    no_show: int | None
    reconfirmed_attending: int
    reconfirmed_not_attending: int
    reconfirmed_unsure: int
    reconfirmation_unanswered: int
    registration_trend: list[RegistrationTrendPoint]
    interest_population: Literal["active_confirmed_and_waitlisted"]
    interest_min_group_size: int
    interests: list[InterestDistribution]


class AudienceEvidence(AudienceSummary):
    """Privacy-aggregated, owner-only evidence; no attendee identities or raw answers."""
    pass


def question_item(question: InterestQuestion) -> InterestQuestionItem:
    return InterestQuestionItem(id=question.id, event_id=question.event_id,
                                prompt=question.prompt, options=parse_options(question))


def owned_event(session: Session, event_id: int, organizer: Principal) -> Event | JSONResponse:
    event = session.get(Event, event_id)
    if event is None:
        return error_response(404, "EVENT_NOT_FOUND", "Event not found")
    if event.organizer_id != organizer.user_id:
        return error_response(403, "FORBIDDEN", "Only the event organizer can view audience data")
    return event


@router.post(
    "/api/events/{event_id}/interest-questions", response_model=InterestQuestionItem,
    status_code=201, operation_id="add_event_interest_question",
    responses={401: {"model": ApiError}, 403: {"model": ApiError}, 404: {"model": ApiError},
               409: {"model": ApiError}},
)
def create_interest_question(
    event_id: Annotated[int, Path(ge=1)], body: InterestQuestionRequest,
    organizer: Annotated[Principal, Depends(require_organizer_account)],
    sessions: Annotated[sessionmaker[Session], Depends(get_sessions)],
) -> InterestQuestionItem | JSONResponse:
    try:
        return question_item(add_question(
            sessions, event_id, organizer.user_id, prompt=body.prompt, options=body.options
        ))
    except PermissionError:
        return error_response(403, "FORBIDDEN", "Only the event organizer can add questions")
    except QuestionUnavailable:
        with sessions() as session:
            if session.get(Event, event_id) is None:
                return error_response(404, "EVENT_NOT_FOUND", "Event not found")
        return error_response(409, "QUESTION_UNAVAILABLE", "Questions can only be added to drafts")
    except (QuestionLimitReached, InvalidInterestAnswers):
        return error_response(409, "QUESTION_CONFLICT", "Duplicate question or question limit reached")


@router.get(
    "/api/events/{event_id}/interest-questions", response_model=InterestQuestionsResponse,
    operation_id="list_published_interest_questions", responses={404: {"model": ApiError}},
)
def list_public_questions(
    event_id: Annotated[int, Path(ge=1)],
    sessions: Annotated[sessionmaker[Session], Depends(get_sessions)],
) -> InterestQuestionsResponse | JSONResponse:
    with sessions() as session:
        event = session.get(Event, event_id)
        if event is None or event.status != EventStatus.PUBLISHED.value:
            return error_response(404, "EVENT_NOT_FOUND", "Event not found")
        questions = session.scalars(select(InterestQuestion).where(
            InterestQuestion.event_id == event_id
        ).order_by(InterestQuestion.id)).all()
        return InterestQuestionsResponse(items=[question_item(q) for q in questions])


@router.get(
    "/api/organizer/events/{event_id}/interest-questions", response_model=InterestQuestionsResponse,
    operation_id="list_organizer_interest_questions",
    responses={401: {"model": ApiError}, 403: {"model": ApiError}, 404: {"model": ApiError}},
)
def list_organizer_questions(
    event_id: Annotated[int, Path(ge=1)],
    organizer: Annotated[Principal, Depends(require_organizer_account)],
    sessions: Annotated[sessionmaker[Session], Depends(get_sessions)],
) -> InterestQuestionsResponse | JSONResponse:
    with sessions() as session:
        event = owned_event(session, event_id, organizer)
        if isinstance(event, JSONResponse):
            return event
        questions = session.scalars(select(InterestQuestion).where(
            InterestQuestion.event_id == event_id
        ).order_by(InterestQuestion.id)).all()
        return InterestQuestionsResponse(items=[question_item(q) for q in questions])


@router.get(
    "/api/events/{event_id}/audience-summary", response_model=AudienceSummary,
    operation_id="get_event_audience_summary",
    responses={401: {"model": ApiError}, 403: {"model": ApiError}, 404: {"model": ApiError}},
)
def get_audience_summary(
    event_id: Annotated[int, Path(ge=1)],
    organizer: Annotated[Principal, Depends(require_organizer_account)],
    sessions: Annotated[sessionmaker[Session], Depends(get_sessions)],
) -> AudienceSummary | JSONResponse:
    with sessions() as session:
        event = owned_event(session, event_id, organizer)
        if isinstance(event, JSONResponse):
            return event
        return AudienceSummary.model_validate(audience_metrics(session, event))


@router.get(
    "/api/events/{event_id}/audience-evidence", response_model=AudienceEvidence,
    operation_id="get_event_audience_evidence",
    responses={401: {"model": ApiError}, 403: {"model": ApiError}, 404: {"model": ApiError}},
)
def get_audience_evidence(
    event_id: Annotated[int, Path(ge=1)],
    organizer: Annotated[Principal, Depends(require_organizer_account)],
    sessions: Annotated[sessionmaker[Session], Depends(get_sessions)],
) -> AudienceEvidence | JSONResponse:
    with sessions() as session:
        event = owned_event(session, event_id, organizer)
        if isinstance(event, JSONResponse):
            return event
        return AudienceEvidence.model_validate(audience_metrics(session, event))
