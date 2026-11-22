from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import select

from app.application.events import (
    EventForbidden, EventNotEditable, create_event_draft, publish_event, update_published_event,
)
from app.domain.models import Base, Event, Notification, Registration
from app.infrastructure.database import create_session_factory, create_sqlite_engine


@pytest.fixture
def context(tmp_path: Path):
    engine = create_sqlite_engine(tmp_path / "published.sqlite3")
    Base.metadata.create_all(engine)
    try:
        sessions = create_session_factory(engine)
        start = datetime.now(UTC) + timedelta(days=10)
        event_id = create_event_draft(
            sessions, organizer_id="owner", title="Community hike", capacity=3,
            event_format="in_person", starts_at=start, ends_at=start + timedelta(hours=2),
            location="Old trail", waitlist_enabled=True,
        )
        publish_event(sessions, event_id, "owner")
        yield sessions, event_id, start
    finally:
        engine.dispose()


def test_basic_published_edits_do_not_notify(context):
    sessions, event_id, _ = context
    changed, notified = update_published_event(sessions, event_id, "owner", title="Updated hike")
    assert (changed, notified) == (True, 0)
    with sessions() as session:
        assert session.get(Event, event_id).title == "Updated hike"
        assert session.scalars(select(Notification)).all() == []


def test_logistics_changes_notify_each_active_participant(context):
    sessions, event_id, start = context
    with sessions.begin() as session:
        session.add_all([
            Registration(event_id=event_id, participant_id="a", status="confirmed"),
            Registration(event_id=event_id, participant_id="b", status="waitlisted"),
            Registration(event_id=event_id, participant_id="c", status="cancelled"),
        ])
    changed, notified = update_published_event(sessions, event_id, "owner",
        starts_at=start + timedelta(hours=1), ends_at=start + timedelta(hours=3),
        location="New trail")
    assert (changed, notified) == (True, 2)
    with sessions() as session:
        assert session.get(Event, event_id).capacity == 3
        messages = session.scalars(select(Notification)).all()
        assert {message.recipient_id for message in messages} == {"a", "b"}
        assert {message.kind for message in messages} == {"event_updated"}


def test_same_values_are_idempotent(context):
    sessions, event_id, _ = context
    assert update_published_event(sessions, event_id, "owner", title="Community hike") == (False, 0)


def test_non_owner_and_invalid_states_are_rejected(context):
    sessions, event_id, start = context
    with pytest.raises(EventForbidden):
        update_published_event(sessions, event_id, "another", title="Incorrect")
    with pytest.raises(ValueError):
        update_published_event(sessions, event_id, "owner", capacity=900)
    with pytest.raises(ValueError):
        update_published_event(sessions, event_id, "owner", ends_at=start - timedelta(minutes=1))
    with sessions.begin() as session:
        session.get(Event, event_id).starts_at = datetime.now(UTC).replace(tzinfo=None) - timedelta(minutes=1)
    with pytest.raises(EventNotEditable):
        update_published_event(sessions, event_id, "owner", title="Too late")
