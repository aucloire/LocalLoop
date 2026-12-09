"""Explicit, insert-only demonstration dataset. Never called by API startup."""
import argparse
import json
from os import getenv
import secrets
from collections import Counter
from datetime import UTC, datetime, timedelta, timezone
from getpass import getpass
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from sqlalchemy import func, or_, select

from app.application.accounts import PASSWORD_HASHER, normalize_email
from app.application.audience import validate_interest_answers
from app.cli.demo_catalog import ORGANIZERS, PARTICIPANTS, Listing, catalog, interest_question
from app.cli.demo_posters import publish_posters, render_poster
from app.domain.models import (
    AttendanceRecord, Event, InterestQuestion, InterestResponse, Notification,
    Reconfirmation, Registration, User,
)
from app.infrastructure.database import create_session_factory, create_sqlite_engine
from app.infrastructure.migrations import check_database_ready

WIB = timezone(timedelta(hours=7))
PREFIX = 'LocalLoop academic demonstration v1'


def identifier(key: str) -> str:
    return str(uuid5(NAMESPACE_URL, f'localloop:academic-demo:v1:{key}'))


def schedule(day: str, clock: str) -> datetime:
    return datetime.fromisoformat(f'{day}T{clock}').replace(tzinfo=WIB).astimezone(UTC).replace(tzinfo=None)


def account_specs():
    for role, names in [('organizer', [name for name, _ in ORGANIZERS]), ('participant', PARTICIPANTS)]:
        for i, name in enumerate(names, 1):
            key = f'{role}{i:02d}'
            yield role, i, identifier(key), normalize_email(f'localloop.demo.{key}@example.com'), name


def add_notice(session, reg, event, kind, title, message, key, when):
    session.add(Notification(recipient_id=reg.participant_id, event_id=event.id,
                             kind=kind, title=title, message=message,
                             dedupe_key=key, created_at=when,
                             read_at=when if when < event.starts_at - timedelta(days=5) else None))


def seed_event(session, item: Listing, index: int, organizers, participants, now, counts, assets):
    starts, ends = schedule(item.first, item.start), schedule(item.last, item.end)
    if ends <= starts:
        raise ValueError(f'Invalid schedule: {item.key}')
    if item.scenario == 'save':
        opens = starts - timedelta(days=7)
    else:
        opens = starts - timedelta(days=30)
    closes = starts - timedelta(hours=2)
    if item.scenario == 'closed':
        closes = min(closes, now - timedelta(hours=1))
    if closes <= opens:
        raise ValueError(f'Invalid registration window: {item.key}')
    status = item.scenario if item.scenario in ('draft', 'cancelled') else 'published'
    completed = ends <= now
    capacity = 8 if item.scenario == 'full' else (24 + index % 4 * 8)
    timing = (f'Start {item.start} WIB ({"listed" if item.official_start else "simulated"}); '
              f'end {item.end} WIB ({"listed" if item.official_end else "simulated"}).')
    source = (f'Public listing: {item.source}\nPast announcements do not establish actual occurrence.'
              if item.source else 'Fictional community activity; not a real event announcement.')
    description = (f'{item.description}\n\n{PREFIX}. Not an official registration channel. '
                   f'Organizer, capacity, registration window and participation are simulated.\n'
                   f'{timing} '
                   + ('Multi-day ranges do not represent continuous sessions.\n' if item.first != item.last else '\n')
                   + source)
    filename, artwork = render_poster(item)
    assets[filename] = artwork
    counts['posters'] += 1
    event = Event(title=item.title, category=item.category, poster_file=filename,
                  poster_focus_x=0.5, poster_focus_y=0.5, poster_zoom=1.0,
                  description=description, organizer_id=organizers[item.organizer],
                  capacity=capacity, event_format=item.event_format, starts_at=starts,
                  ends_at=ends, location=item.venue or None,
                  venue_type=item.venue_type if item.event_format == 'in_person' else None,
                  registration_opens_at=opens, registration_closes_at=closes,
                  waitlist_enabled=item.scenario == 'full', status=status,
                  cancellation_reason='Fictional cancellation: venue unavailable.' if status == 'cancelled' else None)
    session.add(event)
    session.flush()
    counts['events'] += 1
    counts['completed' if completed and status == 'published' else status] += 1
    # Do not create registrations before opening. Far-future listings remain
    # registration-free even if this dataset is installed months later.
    if status == 'draft' or item.scenario == 'save' or opens >= now - timedelta(seconds=1):
        return
    active_count = 12 if index % 3 == 0 else 5 + index % 3
    if item.scenario == 'full':
        active_count = capacity + 3
    question = None
    if status == 'published' and index % 3 == 0 and item.scenario != 'full':
        prompt, options = interest_question(item)
        question = InterestQuestion(event_id=event.id, prompt=prompt,
                                    options_json=json.dumps(options))
        session.add(question)
        session.flush()
        counts['interest_questions'] += 1
    for j in range(active_count + 1):
        # A confirmed seat was available when the extra participant cancelled;
        # do not introduce a free seat in a currently full waitlisted event.
        cancelled = status == 'cancelled' or j == active_count
        waitlisted = item.scenario == 'full' and capacity <= j < active_count and not cancelled
        reg_status = 'cancelled' if cancelled else ('waitlisted' if waitlisted else 'confirmed')
        offset = -capacity if item.scenario == 'full' else index * 7
        participant = participants[(offset + j) % len(participants)]
        latest = min(now, closes) - timedelta(seconds=1)
        fraction = 0.5 if item.scenario == 'full' and cancelled else j + 1
        registered = opens + (latest - opens) * (fraction / (active_count + 3))
        reg = Registration(event_id=event.id, participant_id=participant,
                           status=reg_status, created_at=registered)
        session.add(reg)
        session.flush()
        counts['registrations'] += 1
        counts[f'registration_{reg_status}'] += 1
        if not cancelled:
            kind = 'registration_waitlisted' if waitlisted else 'registration_confirmed'
            add_notice(session, reg, event, kind,
                       'Added to waitlist' if waitlisted else 'Registration confirmed',
                       f'Demonstration registration for {event.title}.',
                       f'registration:{reg.id}', registered)
            counts['notifications'] += 1
        elif status == 'cancelled':
            add_notice(session, reg, event, 'event_cancelled', 'Event cancelled',
                       f'{event.title}: fictional venue cancellation.',
                       f'event-cancelled:{event.id}:{reg.id}', min(now, starts) - timedelta(seconds=1))
            counts['notifications'] += 1
        if question is not None and not cancelled:
            answer = options[j % 2]
            validate_interest_answers(session, event.id, [(question.id, answer)])
            session.add(InterestResponse(registration_id=reg.id, question_id=question.id,
                                         answer=answer, consented=True, created_at=registered))
            counts['interest_responses'] += 1
        if reg_status != 'confirmed':
            continue
        intent = ('attending', 'attending', 'not_attending', 'unsure', None)[j % 5]
        if intent:
            response_time = registered + (min(now, starts) - registered) / 2
            session.add(Reconfirmation(registration_id=reg.id, intent=intent, responded_at=response_time))
            counts['reconfirmations'] += 1
        if completed and j % 5 in (0, 1, 3):
            checked = starts + min(timedelta(minutes=20 + j), (ends - starts) / 2)
            session.add(AttendanceRecord(event_id=event.id, registration_id=reg.id,
                                         participant_id=participant, checked_in_by=event.organizer_id,
                                         checked_in_at=checked))
            add_notice(session, reg, event, 'checked_in', 'Check-in recorded',
                       f'Demonstration attendance at {event.title}.', f'check-in:{reg.id}', checked)
            counts['attendance_records'] += 1
            counts['notifications'] += 1


def seed(database: Path, organizer_password: str, participant_password: str, *,
         dry_run: bool = False, now: datetime | None = None,
         media_dir: Path | None = None) -> dict:
    """Insert the complete v1 dataset atomically; subsequent runs are no-ops.

    The reserved deterministic account identities are the completion marker.
    Partial/conflicting identity sets fail closed instead of repairing or overwriting.
    This is not a synchronization tool: subsequent user edits remain untouched.
    """
    if not database.is_file():
        raise ValueError('Database must already exist; run the migration CLI first')
    if any(not 12 <= len(p) <= 128 for p in (organizer_password, participant_password)):
        raise ValueError('Demo passwords must have 12–128 characters')
    if organizer_password == participant_password:
        raise ValueError('Use distinct organizer and participant demo passwords')
    now = now or datetime.now(UTC)
    if now.tzinfo is None:
        raise ValueError('Expected timezone-aware current time')
    now = now.astimezone(UTC).replace(tzinfo=None)
    today = now.replace(tzinfo=UTC).astimezone(WIB).date()
    listings = catalog(today)
    media_dir = media_dir if media_dir is not None else Path(
        getenv("LOCALLOOP_MEDIA_DIR", str(database.resolve().parent / "event-posters")))
    engine = create_sqlite_engine(database)
    try:
        check_database_ready(engine)
        with create_session_factory(engine)() as session:
            created_posters: list[Path] = []
            assets: dict[str, bytes] = {}
            commit_started = False
            try:
                session.connection().exec_driver_sql('BEGIN IMMEDIATE')
                specs = list(account_specs())
                ids, emails = [s[2] for s in specs], [s[3] for s in specs]
                existing = session.scalars(select(User).where(or_(User.id.in_(ids), User.email.in_(emails)))).all()
                if existing:
                    expected = {(s[2], s[3], s[0]) for s in specs}
                    found = {(u.id, u.email, u.role) for u in existing}
                    if expected != found:
                        raise ValueError('Conflicting or incomplete demo identities; refusing to modify database')
                    count = session.scalar(select(func.count(Event.id)).where(Event.organizer_id.in_(ids[:len(ORGANIZERS)])))
                    session.rollback()
                    return {'status': 'already_seeded', 'existing_demo_organizer_events': count}
                counts = Counter()
                created = min(now, min(schedule(x.first, x.start) for x in listings) - timedelta(days=31))
                organizers, participants = [], []
                # Reuse production email normalization, role values and Argon2id
                # hashing. The ordinary provisioning helper commits independently;
                # use this controlled offline path to retain one atomic transaction.
                for role, i, uid, email, name in specs:
                    # All fictional organizers are accessible with the operator's chosen
                    # demo organizer password; never reuse real account credentials.
                    password = organizer_password if role == 'organizer' else (
                        participant_password if i == 1 else secrets.token_urlsafe(32))
                    session.add(User(id=uid, email=email, full_name=name, role=role,
                                     password_hash=PASSWORD_HASHER.hash(password), created_at=created))
                    (organizers if role == 'organizer' else participants).append(uid)
                    counts[role + 's'] += 1
                session.flush()
                for index, item in enumerate(listings):
                    seed_event(session, item, index, organizers, participants, now, counts, assets)
                session.flush()
                conn = session.connection()
                if conn.exec_driver_sql('PRAGMA integrity_check').scalar() != 'ok':
                    raise ValueError('SQLite integrity check failed')
                if conn.exec_driver_sql('PRAGMA foreign_key_check').first() is not None:
                    raise ValueError('SQLite foreign key check failed')
                if dry_run:
                    session.rollback()
                else:
                    publish_posters(media_dir, assets, created_posters)
                    # If commit outcome is uncertain, prefer harmless orphan files
                    # to deleting artwork that could be referenced by committed rows.
                    commit_started = True
                    session.commit()
                return {'status': 'dry_run' if dry_run else 'seeded', **dict(sorted(counts.items()))}
            except BaseException:
                session.rollback()
                if not commit_started:
                    for poster in created_posters:
                        poster.unlink(missing_ok=True)
                raise
    finally:
        engine.dispose()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database', required=True, type=Path)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--dry-run', action='store_true')
    action.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    # No passwords in command arguments or repository. Dry-run never persists.
    if args.dry_run:
        organizer_password, participant_password = secrets.token_urlsafe(24), secrets.token_urlsafe(24)
    else:
        organizer_password = getpass('Password for all 8 demo organizers: ')
        participant_password = getpass('Demo participant password: ')
    try:
        result = seed(args.database, organizer_password, participant_password, dry_run=args.dry_run)
    except Exception as exc:
        parser.exit(1, f'Seeding failed ({type(exc).__name__}); transaction rolled back.\n' if not isinstance(exc, ValueError) else f'Seeding failed: {exc}\n')
    print(json.dumps(result, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
