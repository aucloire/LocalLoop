"""Consent-aware audience questions, retention controls, and aggregate evidence."""

import json
from datetime import UTC, datetime

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, sessionmaker

from app.domain.models import (
    AttendanceRecord, Event, EventStatus, InterestQuestion, InterestResponse,
    Registration, RegistrationStatus, Reconfirmation,
)

MAX_QUESTIONS = 3
MIN_REPORT_GROUP = 5


class AudienceError(Exception):
    pass


class InvalidInterestAnswers(AudienceError):
    pass


class QuestionLimitReached(AudienceError):
    pass


class QuestionUnavailable(AudienceError):
    pass


def parse_options(question: InterestQuestion) -> list[str]:
    return json.loads(question.options_json)


def add_question(
    sessions: sessionmaker[Session], event_id: int, organizer_id: str,
    *, prompt: str, options: list[str],
) -> InterestQuestion:
    with sessions.begin() as session:
        session.connection().exec_driver_sql("BEGIN IMMEDIATE")
        event = session.get(Event, event_id)
        if event is None:
            raise QuestionUnavailable("Event not found")
        if event.organizer_id != organizer_id:
            raise PermissionError("Only the owning organizer can add questions")
        if event.status != EventStatus.DRAFT.value:
            raise QuestionUnavailable("Questions can only be added to drafts")
        existing = session.scalars(
            select(InterestQuestion).where(InterestQuestion.event_id == event_id)
        ).all()
        if len(existing) >= MAX_QUESTIONS:
            raise QuestionLimitReached("Event has reached its question limit")
        if any(item.prompt.casefold() == prompt.casefold() for item in existing):
            raise InvalidInterestAnswers("Question already exists for event")
        question = InterestQuestion(event_id=event_id, prompt=prompt, options_json=json.dumps(options))
        session.add(question)
        session.flush()
        # Avoid returning an expired ORM object after the transaction closes.
        session.expunge(question)
        return question


def validate_interest_answers(
    session: Session, event_id: int, answers: list[tuple[int, str]],
) -> None:
    """Validate before inserting registration; caller owns BEGIN IMMEDIATE transaction."""
    if not answers:
        return
    question_ids = [question_id for question_id, _ in answers]
    if len(question_ids) != len(set(question_ids)):
        raise InvalidInterestAnswers("A question may only be answered once")
    questions = session.scalars(
        select(InterestQuestion).where(
            InterestQuestion.event_id == event_id,
            InterestQuestion.id.in_(question_ids),
        )
    ).all()
    valid = {question.id: set(parse_options(question)) for question in questions}
    if len(valid) != len(answers):
        raise InvalidInterestAnswers("Question does not belong to the event")
    for question_id, answer in answers:
        if answer not in valid[question_id]:
            raise InvalidInterestAnswers("Answer must match a listed option")


def save_interest_answers(
    session: Session, registration_id: int, answers: list[tuple[int, str]],
) -> None:
    """Only explicitly consented answers reach this function."""
    for question_id, answer in answers:
        session.add(InterestResponse(
            registration_id=registration_id, question_id=question_id,
            answer=answer, consented=True,
        ))


def revoke_interest_consent(
    sessions: sessionmaker[Session], registration_id: int, participant_id: str,
) -> bool | None:
    """Delete collected interest answers. None means the registration isn't owned."""
    with sessions.begin() as session:
        session.connection().exec_driver_sql("BEGIN IMMEDIATE")
        reg = session.get(Registration, registration_id)
        if reg is None or reg.participant_id != participant_id:
            return None
        answers = session.scalars(select(InterestResponse).where(
            InterestResponse.registration_id == registration_id
        )).all()
        for answer in answers:
            session.delete(answer)
        return bool(answers)


def aggregated_interests(session: Session, event_id: int) -> list[dict]:
    questions = session.scalars(
        select(InterestQuestion).where(InterestQuestion.event_id == event_id).order_by(InterestQuestion.id)
    ).all()
    result: list[dict] = []
    for question in questions:
        rows = session.execute(
            select(InterestResponse.answer, func.count(InterestResponse.id))
            .join(Registration, InterestResponse.registration_id == Registration.id)
            .where(
                InterestResponse.question_id == question.id,
                InterestResponse.consented.is_(True),
                Registration.event_id == event_id,
                Registration.status.in_((
                    RegistrationStatus.CONFIRMED.value, RegistrationStatus.WAITLISTED.value,
                )),
            )
            .group_by(InterestResponse.answer)
        ).all()
        counts = dict(rows)
        total = sum(counts.values())
        # Suppress the *entire* distribution if any nonempty answer group is
        # too small: revealing totals and other buckets could expose minorities.
        suppressed = total < MIN_REPORT_GROUP or any(n < MIN_REPORT_GROUP for n in counts.values())
        result.append({
            "question_id": question.id,
            "prompt": question.prompt,
            "suppressed": suppressed,
            "respondents": None if suppressed else total,
            "option_counts": None if suppressed else {
                option: counts.get(option, 0) for option in parse_options(question)
            },
        })
    return result


def audience_metrics(session: Session, event: Event) -> dict:
    statuses = dict(session.execute(
        select(Registration.status, func.count(Registration.id))
        .where(Registration.event_id == event.id)
        .group_by(Registration.status)
    ).all())
    checked = session.scalar(select(func.count(AttendanceRecord.id)).where(
        AttendanceRecord.event_id == event.id
    )) or 0
    confirmed = statuses.get(RegistrationStatus.CONFIRMED.value, 0)
    waitlisted = statuses.get(RegistrationStatus.WAITLISTED.value, 0)
    cancelled = statuses.get(RegistrationStatus.CANCELLED.value, 0)
    completed = (
        event.status == EventStatus.PUBLISHED.value
        and event.ends_at is not None
        and event.ends_at <= datetime.now(UTC).replace(tzinfo=None)
    )
    # Check-ins on later-cancelled registrations remain historical evidence.
    # Count them in the attendance denominator; never exceed 100% by dividing
    # check-ins only by currently-confirmed registrations.
    eligible = session.scalar(
        select(func.count(Registration.id))
        .outerjoin(AttendanceRecord, AttendanceRecord.registration_id == Registration.id)
        .where(Registration.event_id == event.id,
               or_(Registration.status == RegistrationStatus.CONFIRMED.value,
                   AttendanceRecord.id.is_not(None)))
    ) or 0
    missed = None
    rate = None
    if completed:
        missed = session.scalar(
            select(func.count(Registration.id))
            .outerjoin(AttendanceRecord, AttendanceRecord.registration_id == Registration.id)
            .where(Registration.event_id == event.id,
                   Registration.status == RegistrationStatus.CONFIRMED.value,
                   AttendanceRecord.id.is_(None))
        ) or 0
        rate = round(100 * checked / eligible, 2) if eligible else None
    reconfirmed = dict(session.execute(
        select(Reconfirmation.intent, func.count(Reconfirmation.id))
        .join(Registration, Registration.id == Reconfirmation.registration_id)
        .where(Registration.event_id == event.id,
               Registration.status == RegistrationStatus.CONFIRMED.value)
        .group_by(Reconfirmation.intent)
    ).all())
    daily = session.execute(
        select(func.date(Registration.created_at), func.count(Registration.id))
        .where(Registration.event_id == event.id)
        .group_by(func.date(Registration.created_at))
        .order_by(func.date(Registration.created_at))
    ).all()
    return {
        "event_id": event.id, "event_title": event.title,
        "event_status": event.status,
        "total_registrations": confirmed + waitlisted + cancelled,
        "confirmed": confirmed, "waitlisted": waitlisted,
        "cancelled": cancelled, "checked_in": checked,
        "attendance_eligible": eligible,
        "attendance_rate_percent": rate,
        "no_show": missed,
        "reconfirmed_attending": reconfirmed.get("attending", 0),
        "reconfirmed_not_attending": reconfirmed.get("not_attending", 0),
        "reconfirmed_unsure": reconfirmed.get("unsure", 0),
        "reconfirmation_unanswered": confirmed - sum(reconfirmed.values()),
        "registration_trend": [
            {"date": date, "registrations": count} for date, count in daily
        ],
        "interest_population": "active_confirmed_and_waitlisted",
        "interest_min_group_size": MIN_REPORT_GROUP,
        "interests": aggregated_interests(session, event.id),
    }
