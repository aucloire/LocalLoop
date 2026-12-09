from datetime import UTC, datetime

from sqlalchemy import func, select

from app.application.accounts import authenticate_account
from app.application.audience import aggregated_interests
from app.cli.seed_demo import seed
from app.domain.models import AttendanceRecord, Event, Notification, Registration, User
from app.infrastructure.database import create_session_factory, create_sqlite_engine
from app.infrastructure.migrations import migrate_database

NOW = datetime(2026, 12, 9, 9, tzinfo=UTC)
ORGANIZER_PASSWORD = 'test-organizer-only-987'
PARTICIPANT_PASSWORD = 'test-participant-only-654'


def test_demo_seed_transaction_and_idempotence(tmp_path):
    path = tmp_path / 'isolated.sqlite3'
    engine = create_sqlite_engine(path)
    migrate_database(engine)
    sessions = create_session_factory(engine)
    with sessions.begin() as session:
        session.add(User(id='existing-user', email='existing@example.com', role='participant',
                         full_name='Existing User', password_hash='unchanged'))
    def run(dry_run=False):
        return seed(path, ORGANIZER_PASSWORD, PARTICIPANT_PASSWORD, dry_run=dry_run, now=NOW)
    preview = run(True)
    assert preview['status'] == 'dry_run'
    with sessions() as session:
        assert session.scalar(select(func.count(User.id))) == 1
        assert session.scalar(select(func.count(Event.id))) == 0
    result = run()
    assert result['events'] == 40
    assert result['organizers'] == 8 and result['participants'] == 40
    assert result['registrations'] >= 200
    assert result['registration_waitlisted'] > 0
    assert result['registration_cancelled'] > 0
    assert result['attendance_records'] > 0
    assert {k: v for k, v in result.items() if k != 'status'} == {k: v for k, v in preview.items() if k != 'status'}
    with sessions() as session:
        assert session.get(User, 'existing-user').password_hash == 'unchanged'
        assert session.scalar(select(func.count(User.id))) == 49
        assert session.scalar(select(func.count(Event.id))) == result['events']
        assert session.scalar(select(func.count(Notification.id))) == result['notifications']
        assert session.scalar(select(func.count(Registration.id))) == result['registrations']
        assert session.connection().exec_driver_sql('PRAGMA foreign_key_check').all() == []
        assert session.connection().exec_driver_sql('PRAGMA integrity_check').scalar() == 'ok'
        events = session.scalars(select(Event)).all()
        for event in events:
            regs = session.scalars(select(Registration).where(Registration.event_id == event.id)).all()
            confirmed = sum(r.status == 'confirmed' for r in regs)
            assert confirmed <= event.capacity
            if any(r.status == 'waitlisted' for r in regs):
                assert event.waitlist_enabled and confirmed == event.capacity
            if event.status == 'draft':
                assert not regs
            if event.status == 'cancelled':
                assert all(r.status == 'cancelled' for r in regs)
            if event.starts_at > NOW.replace(tzinfo=None) and event.registration_opens_at > NOW.replace(tzinfo=None):
                assert not regs
            for r in regs:
                assert event.registration_opens_at <= r.created_at < event.registration_closes_at
            for checkin in session.scalars(select(AttendanceRecord).where(AttendanceRecord.event_id == event.id)):
                assert event.starts_at <= checkin.checked_in_at <= event.ends_at
                assert checkin.checked_in_at <= NOW.replace(tzinfo=None)
                assert session.get(Registration, checkin.registration_id).status == 'confirmed'
        assert any(not question['suppressed'] for e in events for question in aggregated_interests(session, e.id))
    assert authenticate_account(sessions, 'localloop.demo.organizer01@example.com', ORGANIZER_PASSWORD).role.value == 'organizer'
    assert authenticate_account(sessions, 'localloop.demo.participant01@example.com', PARTICIPANT_PASSWORD).role.value == 'participant'
    assert run()['status'] == 'already_seeded'
    with sessions() as session:
        assert session.scalar(select(func.count(Event.id))) == result['events']
        assert session.scalar(select(func.count(Registration.id))) == result['registrations']
    engine.dispose()


def test_seed_rejects_identity_collision(tmp_path):
    import pytest

    path = tmp_path / 'collision.sqlite3'
    engine = create_sqlite_engine(path)
    migrate_database(engine)
    sessions = create_session_factory(engine)
    with sessions.begin() as session:
        session.add(User(id='unrelated-user', email='localloop.demo.organizer01@example.com',
                         role='participant', password_hash='unchanged'))
    with pytest.raises(ValueError, match='Conflicting or incomplete'):
        seed(path, ORGANIZER_PASSWORD, PARTICIPANT_PASSWORD, now=NOW)
    with sessions() as session:
        assert session.scalar(select(func.count(User.id))) == 1
        assert session.scalar(select(func.count(Event.id))) == 0
        assert session.get(User, 'unrelated-user').password_hash == 'unchanged'
    engine.dispose()


def test_seed_rolls_back_after_partial_insert(tmp_path, monkeypatch):
    import pytest
    from app.cli import seed_demo

    path = tmp_path / 'failure.sqlite3'
    engine = create_sqlite_engine(path)
    migrate_database(engine)
    sessions = create_session_factory(engine)
    original = seed_demo.seed_event

    def fail_after_first(session, item, index, *args):
        if index == 1:
            raise RuntimeError('simulated failure')
        original(session, item, index, *args)

    monkeypatch.setattr(seed_demo, 'seed_event', fail_after_first)
    with pytest.raises(RuntimeError, match='simulated failure'):
        seed(path, ORGANIZER_PASSWORD, PARTICIPANT_PASSWORD, now=NOW)
    with sessions() as session:
        for model in (User, Event, Registration, Notification, AttendanceRecord):
            assert session.scalar(select(func.count(model.id))) == 0
    engine.dispose()
