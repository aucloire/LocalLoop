from collections.abc import Iterator
from pathlib import Path
import sqlite3

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError

from app.cli.migrate import main as migrate_cli
from app.domain.models import Base, Event, Registration
from app.infrastructure.database import create_session_factory, create_sqlite_engine
from app.infrastructure.migrations import (
    CURRENT_SCHEMA_VERSION,
    MigrationRequired,
    UnsupportedSchema,
    check_database_ready,
    ensure_database_ready,
    migrate_database,
)
from app.main import app


@pytest.fixture
def database(tmp_path: Path) -> Iterator[Path]:
    yield tmp_path / "localloop.sqlite3"


def create_legacy_database(path: Path, *, with_waitlist: bool = False) -> None:
    """Simulate pre-versioned tables with real participation data."""
    with sqlite3.connect(path) as conn:
        conn.executescript(
            """
            CREATE TABLE events (
                id INTEGER PRIMARY KEY, title VARCHAR(200) NOT NULL,
                capacity INTEGER NOT NULL, status VARCHAR(16) NOT NULL,
                CONSTRAINT ck_events_positive_capacity CHECK(capacity > 0)
            );
            CREATE TABLE registrations (
                id INTEGER PRIMARY KEY, event_id INTEGER NOT NULL REFERENCES events(id),
                participant_id VARCHAR(64) NOT NULL, status VARCHAR(16) NOT NULL,
                created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE UNIQUE INDEX uq_registrations_active_participant
                ON registrations(event_id, participant_id)
                WHERE status IN ('confirmed', 'waitlisted');
            INSERT INTO events (id, title, capacity, status)
                VALUES (7, 'Preserve this event', 3, 'published');
            INSERT INTO registrations (id, event_id, participant_id, status)
                VALUES (8, 7, 'participant-legacy', 'confirmed');
            """
        )
        if with_waitlist:
            conn.executescript(
                """
                ALTER TABLE events ADD COLUMN waitlist_enabled BOOLEAN NOT NULL DEFAULT 0;
                CREATE TABLE waitlist_offers (
                    id INTEGER PRIMARY KEY,
                    registration_id INTEGER NOT NULL REFERENCES registrations(id),
                    status VARCHAR(16) NOT NULL,
                    expires_at DATETIME NOT NULL,
                    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                """
            )


def test_fresh_database_initializes_and_records_version(database: Path) -> None:
    engine = create_sqlite_engine(database)
    try:
        ensure_database_ready(engine)
        check_database_ready(engine)
        assert set(Base.metadata.tables).issubset(set(inspect(engine).get_table_names()))
        with engine.connect() as conn:
            rows = conn.exec_driver_sql("SELECT version FROM schema_migrations").fetchall()
        assert rows == [(v,) for v in range(1, CURRENT_SCHEMA_VERSION + 1)]
        assert migrate_database(engine) is False
    finally:
        engine.dispose()


def test_legacy_database_requires_explicit_migration(database: Path) -> None:
    create_legacy_database(database)
    engine = create_sqlite_engine(database)
    try:
        with pytest.raises(MigrationRequired, match="explicit migration"):
            ensure_database_ready(engine)
        with engine.connect() as conn:
            assert "schema_migrations" not in inspect(conn).get_table_names()
            assert "organizer_id" not in {x["name"] for x in inspect(conn).get_columns("events")}
    finally:
        engine.dispose()


def test_migration_preserves_legacy_events_and_registrations(database: Path) -> None:
    create_legacy_database(database)
    engine = create_sqlite_engine(database)
    try:
        assert migrate_database(engine) is True
        sessions = create_session_factory(engine)
        with sessions() as session:
            event = session.get(Event, 7)
            registration = session.get(Registration, 8)
            assert event.title == "Preserve this event"
            assert event.status == "published"
            assert event.capacity == 3
            assert event.waitlist_enabled is False
            assert event.organizer_id is None
            assert event.event_format is None
            assert registration.participant_id == "participant-legacy"
            assert registration.event_id == 7
        assert "users" in inspect(engine).get_table_names()
        check_database_ready(engine)
        assert migrate_database(engine) is False
    finally:
        engine.dispose()


def test_migration_handles_partially_upgraded_legacy_database(database: Path) -> None:
    create_legacy_database(database, with_waitlist=True)
    engine = create_sqlite_engine(database)
    try:
        assert migrate_database(engine)
        with engine.connect() as conn:
            indexes = {x["name"] for x in inspect(conn).get_indexes("waitlist_offers")}
            assert "uq_waitlist_offers_pending_registration" in indexes
            names = {c["name"] for c in inspect(conn).get_columns("events")}
            assert {"waitlist_enabled", "organizer_id", "event_format", "starts_at", "ends_at", "location"} <= names
        check_database_ready(engine)
    finally:
        engine.dispose()


def test_legacy_event_format_has_check_constraint(database: Path) -> None:
    create_legacy_database(database)
    engine = create_sqlite_engine(database)
    try:
        migrate_database(engine)
        with pytest.raises(IntegrityError):
            with engine.begin() as conn:
                conn.exec_driver_sql("UPDATE events SET event_format='invented' WHERE id=7")
    finally:
        engine.dispose()


def test_unknown_database_not_modified_and_migration_rolls_back(database: Path) -> None:
    with sqlite3.connect(database) as conn:
        conn.execute("CREATE TABLE unrelated_app (id INTEGER PRIMARY KEY)")
    engine = create_sqlite_engine(database)
    try:
        with pytest.raises(UnsupportedSchema, match="no LocalLoop schema"):
            migrate_database(engine)
        assert inspect(engine).get_table_names() == ["unrelated_app"]
    finally:
        engine.dispose()


def test_malformed_legacy_schema_is_left_unmodified(database: Path) -> None:
    with sqlite3.connect(database) as conn:
        conn.execute("CREATE TABLE events (id INTEGER PRIMARY KEY)")
        conn.execute("CREATE TABLE registrations (id INTEGER PRIMARY KEY)")
    engine = create_sqlite_engine(database)
    try:
        with pytest.raises(UnsupportedSchema):
            migrate_database(engine)
        assert "schema_migrations" not in inspect(engine).get_table_names()
        assert {x["name"] for x in inspect(engine).get_columns("events")} == {"id"}
    finally:
        engine.dispose()


def test_duplicate_legacy_data_rolls_back_columns_and_indexes(database: Path) -> None:
    create_legacy_database(database)
    with sqlite3.connect(database) as conn:
        conn.execute("DROP INDEX uq_registrations_active_participant")
        conn.execute(
            "INSERT INTO registrations (event_id, participant_id, status) "
            "VALUES (7, 'participant-legacy', 'confirmed')"
        )
    engine = create_sqlite_engine(database)
    try:
        with pytest.raises(IntegrityError):
            migrate_database(engine)
        with engine.connect() as conn:
            assert "organizer_id" not in _column_names(conn, "events")
            assert "schema_migrations" not in inspect(conn).get_table_names()
            assert "users" not in inspect(conn).get_table_names()
    finally:
        engine.dispose()


def _column_names(connection, table: str) -> set[str]:
    return {x["name"] for x in inspect(connection).get_columns(table)}


def test_newer_unknown_schema_version_is_rejected(database: Path) -> None:
    engine = create_sqlite_engine(database)
    try:
        migrate_database(engine)
        with engine.begin() as conn:
            conn.exec_driver_sql("INSERT INTO schema_migrations (version) VALUES (99)")
        with pytest.raises(MigrationRequired):
            ensure_database_ready(engine)
        with pytest.raises(UnsupportedSchema, match="Unsupported schema history"):
            migrate_database(engine)
    finally:
        engine.dispose()


def test_current_schema_missing_columns_is_detected(database: Path) -> None:
    engine = create_sqlite_engine(database)
    try:
        migrate_database(engine)
        with engine.begin() as conn:
            conn.exec_driver_sql("DROP TABLE users")
        with pytest.raises(UnsupportedSchema, match="users"):
            check_database_ready(engine)
    finally:
        engine.dispose()


def test_full_api_startup_refuses_legacy_database(
    database: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    create_legacy_database(database)
    monkeypatch.setenv("LOCALLOOP_DATABASE_PATH", str(database))
    with pytest.raises(MigrationRequired):
        with TestClient(app):
            pass
    engine = create_sqlite_engine(database)
    try:
        migrate_database(engine)
    finally:
        engine.dispose()
    with TestClient(app) as client:
        assert client.get("/api/events").json()["items"][0]["id"] == 7


def test_cli_migrates_and_can_check_database(
    database: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    create_legacy_database(database)
    monkeypatch.setattr("sys.argv", ["migrate", "--database", str(database), "--check"])
    with pytest.raises(SystemExit) as err:
        migrate_cli()
    assert err.value.code == 1
    with sqlite3.connect(database) as conn:
        assert conn.execute("SELECT count(*) FROM sqlite_master WHERE name='schema_migrations'").fetchone()[0] == 0

    monkeypatch.setattr("sys.argv", ["migrate", "--database", str(database)])
    assert migrate_cli() == 0
    assert f"Upgraded: schema version {CURRENT_SCHEMA_VERSION}" in capsys.readouterr().out
    monkeypatch.setattr("sys.argv", ["migrate", "--database", str(database), "--check"])
    assert migrate_cli() == 0
    assert "ready" in capsys.readouterr().out


def test_check_does_not_create_missing_database(
    database: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("sys.argv", ["migrate", "--database", str(database), "--check"])
    with pytest.raises(SystemExit) as err:
        migrate_cli()
    assert err.value.code == 1
    assert not database.exists()


def test_existing_v2_event_data_upgrades_to_v3_without_loss(database: Path) -> None:
    """Exercise a pre-v3 database with real event fields and schema v2 history."""
    engine = create_sqlite_engine(database)
    try:
        migrate_database(engine)
        with engine.begin() as conn:
            conn.exec_driver_sql(
                "INSERT INTO events (id, title, capacity, status, event_format, "
                "waitlist_enabled, location) VALUES "
                "(42, 'Preserve existing workshop', 12, 'published', "
                "'in_person', 1, 'Original Hall')"
            )
            conn.exec_driver_sql("DELETE FROM schema_migrations WHERE version >= 3")
            conn.exec_driver_sql("ALTER TABLE users DROP COLUMN full_name")
            for column in (
                "category", "description", "registration_opens_at",
                "registration_closes_at", "cancellation_reason",
            ):
                conn.exec_driver_sql(f"ALTER TABLE events DROP COLUMN {column}")

        with pytest.raises(MigrationRequired):
            check_database_ready(engine)
        assert migrate_database(engine) is True
        check_database_ready(engine)
        with engine.connect() as conn:
            event = conn.exec_driver_sql(
                "SELECT title, capacity, location, category FROM events WHERE id=42"
            ).one()
            assert tuple(event) == ("Preserve existing workshop", 12, "Original Hall", None)
            assert conn.exec_driver_sql(
                "SELECT version FROM schema_migrations ORDER BY version"
            ).fetchall() == [(v,) for v in range(1, CURRENT_SCHEMA_VERSION + 1)]
        assert migrate_database(engine) is False
    finally:
        engine.dispose()


def test_existing_v3_user_records_upgrade_to_v4_without_reset(database: Path) -> None:
    engine = create_sqlite_engine(database)
    try:
        migrate_database(engine)
        with engine.begin() as conn:
            conn.exec_driver_sql(
                "INSERT INTO users (id, email, password_hash, role) "
                "VALUES ('legacy-1', 'legacy@example.com', 'argon2hash', 'participant')"
            )
            # Reproduce the pre-Batch-B schema of a non-disposable database.
            conn.exec_driver_sql("DELETE FROM schema_migrations WHERE version >= 4")
            conn.exec_driver_sql("ALTER TABLE users DROP COLUMN full_name")
        with pytest.raises(MigrationRequired):
            check_database_ready(engine)
        assert migrate_database(engine) is True
        check_database_ready(engine)
        with engine.connect() as conn:
            row = conn.exec_driver_sql(
                "SELECT id, email, role, full_name FROM users WHERE id='legacy-1'"
            ).one()
            assert tuple(row) == ("legacy-1", "legacy@example.com", "participant", None)
            assert conn.exec_driver_sql(
                "SELECT version FROM schema_migrations ORDER BY version"
            ).fetchall() == [(v,) for v in range(1, CURRENT_SCHEMA_VERSION + 1)]
        assert migrate_database(engine) is False
    finally:
        engine.dispose()
