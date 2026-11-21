"""Transactional in-app notifications; no email, push or background scheduler."""
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.models import Notification


def enqueue(
    session: Session, *, recipient_id: str, event_id: int,
    kind: str, title: str, message: str, dedupe_key: str,
    offer_id: int | None = None,
) -> bool:
    """Create at most one message for a lifecycle transition in its transaction.

    The callers hold SQLite BEGIN IMMEDIATE, so a read-before-insert cannot
    race another writer; the database unique constraint is the final guard.
    """
    if session.scalar(select(Notification.id).where(Notification.dedupe_key == dedupe_key)) is not None:
        return False
    session.add(Notification(
        recipient_id=recipient_id, event_id=event_id, offer_id=offer_id,
        kind=kind, title=title, message=message, dedupe_key=dedupe_key,
    ))
    return True


def timestamp_utc(now: datetime) -> datetime:
    return now.astimezone(UTC).replace(tzinfo=None) if now.tzinfo else now
