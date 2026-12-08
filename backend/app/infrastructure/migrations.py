"""Explicit, transactional SQLite schema upgrades for LocalLoop.

The initial migration adopts databases created before migration tracking existed.
Future schema changes should add a new numbered migration, not edit this one.
"""

from sqlalchemy import Connection, Engine, inspect

from app.domain.models import AuthRateLimit, Base, InterestQuestion, InterestResponse, Notification

CURRENT_SCHEMA_VERSION = 10
AUDIENCE_TABLES = {"interest_questions", "interest_responses"}
NOTIFICATION_TABLE = Notification.__tablename__
RATE_LIMIT_TABLE = AuthRateLimit.__tablename__
VERSION_TABLE = "schema_migrations"

# Only these Event columns were introduced after its original SQLite table.
# Inline CHECK on a newly-added event_format preserves its allowed values.
REQUIRED_UNIQUE_KEYS = {
    "users": {("email",)},
    "reconfirmations": {("registration_id",)},
    "attendance_records": {("event_id", "participant_id"), ("registration_id",)},
    "interest_questions": {("event_id", "prompt")},
    "interest_responses": {("registration_id", "question_id")},
    "notifications": {("dedupe_key",)},
}

EVENT_V7_ADDITIONS = {
    "latitude": "FLOAT CHECK (latitude IS NULL OR latitude BETWEEN -90 AND 90)",
    "longitude": "FLOAT CHECK (longitude IS NULL OR longitude BETWEEN -180 AND 180)",
    "venue_type": "VARCHAR(16) CHECK (venue_type IS NULL OR venue_type IN ('indoor', 'outdoor', 'mixed', 'unknown'))",
}

EVENT_V9_ADDITIONS = {
    "poster_file": "VARCHAR(80)",
    "poster_focus_x": "FLOAT DEFAULT 0.5 CHECK (poster_focus_x BETWEEN 0 AND 1)",
    "poster_focus_y": "FLOAT DEFAULT 0.5 CHECK (poster_focus_y BETWEEN 0 AND 1)",
    "poster_zoom": "FLOAT DEFAULT 1.0 CHECK (poster_zoom BETWEEN 1 AND 2)",
}

EVENT_V3_ADDITIONS = {
    "category": "VARCHAR(64)",
    "description": "VARCHAR(2000)",
    "registration_opens_at": "DATETIME",
    "registration_closes_at": "DATETIME",
    "cancellation_reason": "VARCHAR(500)",
}

LEGACY_EVENT_ADDITIONS = {
    "waitlist_enabled": "BOOLEAN NOT NULL DEFAULT 0",
    "organizer_id": "VARCHAR(64)",
    "event_format": (
        "VARCHAR(16) CHECK (event_format IS NULL "
        "OR event_format IN ('in_person', 'online'))"
    ),
    "starts_at": "DATETIME",
    "ends_at": "DATETIME",
    "location": "VARCHAR(240)",
}


class MigrationRequired(RuntimeError):
    """An existing database must be backed up and upgraded explicitly."""


class UnsupportedSchema(RuntimeError):
    """The database cannot be upgraded without inspecting its schema."""


def _tables(connection: Connection) -> set[str]:
    return set(inspect(connection).get_table_names())


def _columns(connection: Connection, table: str) -> set[str]:
    return {column["name"] for column in inspect(connection).get_columns(table)}


def _applied_versions(connection: Connection, tables: set[str]) -> list[int]:
    if VERSION_TABLE not in tables:
        return []
    return list(
        connection.exec_driver_sql(
            "SELECT version FROM schema_migrations ORDER BY version"
        ).scalars()
    )


def _verify_schema(connection: Connection, *, version: int = CURRENT_SCHEMA_VERSION) -> None:
    inspector = inspect(connection)
    tables = set(inspector.get_table_names())
    for name, table in Base.metadata.tables.items():
        if (version == 1 and name == RATE_LIMIT_TABLE) or (version < 5 and name in AUDIENCE_TABLES) or (version < 6 and name == NOTIFICATION_TABLE):
            continue
        if name not in tables:
            raise UnsupportedSchema(f"Missing LocalLoop table: {name}")
        present = _columns(connection, name)
        absent = {column.name for column in table.columns} - present
        if name == "events":
            if version < 3:
                absent -= EVENT_V3_ADDITIONS.keys()
            if version < 7:
                absent -= EVENT_V7_ADDITIONS.keys()
            if version < 9:
                absent -= EVENT_V9_ADDITIONS.keys()
            if version < 10:
                absent.discard("courtslot_facility_id")
        if name == "users" and version < 4:
            absent.discard("full_name")
        if absent:
            raise UnsupportedSchema(f"Missing columns in {name}: {', '.join(sorted(absent))}")
        existing_indexes = {index["name"] for index in inspector.get_indexes(name)}
        required_indexes = {index.name for index in table.indexes}
        if not required_indexes.issubset(existing_indexes):
            raise UnsupportedSchema(f"Missing required index on {name}")
        existing_unique_keys = {
            tuple(constraint["column_names"])
            for constraint in inspector.get_unique_constraints(name)
        } | {
            tuple(index["column_names"])
            for index in inspector.get_indexes(name)
            if index["unique"]
        }
        if not REQUIRED_UNIQUE_KEYS.get(name, set()).issubset(existing_unique_keys):
            raise UnsupportedSchema(f"Missing required unique constraint on {name}")
        if name == RATE_LIMIT_TABLE and inspector.get_pk_constraint(name).get(
            "constrained_columns"
        ) != ["scope", "identity_hash"]:
            raise UnsupportedSchema("Missing rate-limit composite primary key")


def _upgrade_unversioned(connection: Connection, tables: set[str]) -> None:
    known_tables = set(Base.metadata.tables) - {RATE_LIMIT_TABLE, NOTIFICATION_TABLE} - AUDIENCE_TABLES
    if RATE_LIMIT_TABLE in tables or NOTIFICATION_TABLE in tables or (AUDIENCE_TABLES & tables):
        raise UnsupportedSchema("Unexpected unversioned rate-limit table")
    if tables and not (tables & known_tables):
        raise UnsupportedSchema("Database contains tables but no LocalLoop schema")
    if ("events" in tables) != ("registrations" in tables):
        raise UnsupportedSchema("Incomplete legacy event/registration schema")

    for name in tables & known_tables:
        expected = {column.name for column in Base.metadata.tables[name].columns}
        if name == "events":
            allowed_missing = (
                set(LEGACY_EVENT_ADDITIONS) | set(EVENT_V3_ADDITIONS)
                | set(EVENT_V7_ADDITIONS) | set(EVENT_V9_ADDITIONS)
                | {"courtslot_facility_id"}
            )
        else:
            allowed_missing = {"full_name"} if name == "users" else set()
        missing = expected - _columns(connection, name) - allowed_missing
        if missing:
            raise UnsupportedSchema(
                f"Unrecognized legacy schema for {name}: missing {', '.join(sorted(missing))}"
            )

    if "events" in tables:
        existing_columns = _columns(connection, "events")
        for name, definition in LEGACY_EVENT_ADDITIONS.items():
            if name not in existing_columns:
                connection.exec_driver_sql(f"ALTER TABLE events ADD COLUMN {name} {definition}")

    # Create tables introduced since the legacy database was initialized.
    version_one_tables = [
        table for table in Base.metadata.tables.values() if table.name not in {RATE_LIMIT_TABLE, NOTIFICATION_TABLE} and table.name not in AUDIENCE_TABLES
    ]
    Base.metadata.create_all(connection, tables=version_one_tables, checkfirst=True)
    # create_all skips indexes when the legacy table already existed.
    for table in version_one_tables:
        for index in table.indexes:
            index.create(connection, checkfirst=True)

    violations = connection.exec_driver_sql("PRAGMA foreign_key_check").fetchall()
    if violations:
        raise UnsupportedSchema("Existing records violate foreign-key constraints")
    _verify_schema(connection, version=1)


def migrate_database(engine: Engine) -> bool:
    """Apply pending migrations atomically. Returns True if a change was made."""
    with engine.connect() as connection:
        try:
            # SQLite DDL participates in rollback only with an explicit BEGIN.
            connection.exec_driver_sql("BEGIN IMMEDIATE")
            tables = _tables(connection)
            versions = _applied_versions(connection, tables)
            if versions == list(range(1, CURRENT_SCHEMA_VERSION + 1)):
                _verify_schema(connection)
                connection.commit()
                return False
            if versions != [] and versions not in [
                list(range(1, v + 1)) for v in range(1, CURRENT_SCHEMA_VERSION)
            ]:
                raise UnsupportedSchema(
                    f"Unsupported schema history {versions}; expected a sequential history through schema {CURRENT_SCHEMA_VERSION}"
                )

            if not versions:
                # Adopt the pre-versioned schema before applying later migrations.
                _upgrade_unversioned(connection, tables - {VERSION_TABLE})
                connection.exec_driver_sql(
                    "CREATE TABLE IF NOT EXISTS schema_migrations ("
                    "version INTEGER PRIMARY KEY, "
                    "applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)"
                )
                connection.exec_driver_sql(
                    "INSERT INTO schema_migrations (version) VALUES (1)"
                )
                versions = [1]
            else:
                _verify_schema(connection, version=versions[-1])

            if versions == [1]:
                # Version 2: atomic authentication counters.
                AuthRateLimit.__table__.create(connection, checkfirst=True)
                _verify_schema(connection, version=2)
                connection.exec_driver_sql(
                    "INSERT INTO schema_migrations (version) VALUES (2)"
                )

            if 3 not in versions:
                # Version 3: richer event catalog and registration windows.
                existing = _columns(connection, "events")
                for column, definition in EVENT_V3_ADDITIONS.items():
                    if column not in existing:
                        connection.exec_driver_sql(f"ALTER TABLE events ADD COLUMN {column} {definition}")
                _verify_schema(connection, version=3)
                connection.exec_driver_sql("INSERT INTO schema_migrations (version) VALUES (3)")

            if 4 not in versions:
                # Version 4: optional display name for participant/organizer profiles.
                if "full_name" not in _columns(connection, "users"):
                    connection.exec_driver_sql("ALTER TABLE users ADD COLUMN full_name VARCHAR(120)")
                _verify_schema(connection, version=4)
                connection.exec_driver_sql("INSERT INTO schema_migrations (version) VALUES (4)")

            if 5 not in versions:
                # Schema v5: optional interest questions and consented answers.
                InterestQuestion.__table__.create(connection, checkfirst=True)
                InterestResponse.__table__.create(connection, checkfirst=True)
                _verify_schema(connection, version=5)
                connection.exec_driver_sql("INSERT INTO schema_migrations (version) VALUES (5)")

            if 6 not in versions:
                # Schema v6: persistent in-app notifications.
                Notification.__table__.create(connection, checkfirst=True)
                _verify_schema(connection, version=6)
                connection.exec_driver_sql("INSERT INTO schema_migrations (version) VALUES (6)")

            if 7 not in versions:
                # Schema v7: optional coordinates and venue classification.
                existing = _columns(connection, "events")
                for column, definition in EVENT_V7_ADDITIONS.items():
                    if column not in existing:
                        connection.exec_driver_sql(f"ALTER TABLE events ADD COLUMN {column} {definition}")
                _verify_schema(connection, version=7)
                connection.exec_driver_sql("INSERT INTO schema_migrations (version) VALUES (7)")

            if 8 not in versions:
                # SQLite cannot alter a CHECK constraint; copy notifications atomically.
                connection.exec_driver_sql("""
                    CREATE TABLE notifications_v8 (
                        id INTEGER PRIMARY KEY,
                        recipient_id VARCHAR(64) NOT NULL,
                        event_id INTEGER NOT NULL,
                        offer_id INTEGER,
                        kind VARCHAR(32) NOT NULL,
                        title VARCHAR(120) NOT NULL,
                        message VARCHAR(500) NOT NULL,
                        dedupe_key VARCHAR(180) NOT NULL,
                        created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                        read_at DATETIME,
                        CONSTRAINT ck_notifications_kind CHECK (
                            kind IN ('registration_confirmed', 'registration_waitlisted',
                            'seat_offer', 'offer_accepted', 'event_cancelled', 'checked_in',
                            'reconfirmation_reminder', 'event_updated')
                        ),
                        CONSTRAINT uq_notifications_dedupe_key UNIQUE (dedupe_key)
                    )
                """)
                connection.exec_driver_sql("""
                    INSERT INTO notifications_v8
                      (id, recipient_id, event_id, offer_id, kind, title, message,
                       dedupe_key, created_at, read_at)
                    SELECT id, recipient_id, event_id, offer_id, kind, title, message,
                           dedupe_key, created_at, read_at FROM notifications
                """)
                connection.exec_driver_sql("DROP TABLE notifications")
                connection.exec_driver_sql("ALTER TABLE notifications_v8 RENAME TO notifications")
                for index in Notification.__table__.indexes:
                    index.create(connection, checkfirst=True)
                _verify_schema(connection, version=8)
                connection.exec_driver_sql("INSERT INTO schema_migrations (version) VALUES (8)")

            if 9 not in versions:
                existing = _columns(connection, "events")
                for column, definition in EVENT_V9_ADDITIONS.items():
                    if column not in existing:
                        connection.exec_driver_sql(f"ALTER TABLE events ADD COLUMN {column} {definition}")
                # SQLite may reject adding NOT NULL + CHECK columns to legacy rows.
                # Backfill first, then enforce non-null on subsequent writes.
                connection.exec_driver_sql("""
                    UPDATE events SET
                        poster_focus_x = COALESCE(poster_focus_x, 0.5),
                        poster_focus_y = COALESCE(poster_focus_y, 0.5),
                        poster_zoom = COALESCE(poster_zoom, 1.0)
                """)
                for operation in ("INSERT", "UPDATE"):
                    connection.exec_driver_sql(f"""
                        CREATE TRIGGER IF NOT EXISTS ck_events_poster_framing_{operation.lower()}
                        BEFORE {operation} ON events
                        WHEN NEW.poster_focus_x IS NULL OR NEW.poster_focus_y IS NULL
                             OR NEW.poster_zoom IS NULL
                        BEGIN
                            SELECT RAISE(ABORT, 'Poster framing cannot be null');
                        END
                    """)
                _verify_schema(connection, version=9)
                connection.exec_driver_sql("INSERT INTO schema_migrations (version) VALUES (9)")

            if 10 not in versions:
                if "courtslot_facility_id" not in _columns(connection, "events"):
                    connection.exec_driver_sql("ALTER TABLE events ADD COLUMN courtslot_facility_id VARCHAR(128)")
                _verify_schema(connection, version=10)
                connection.exec_driver_sql("INSERT INTO schema_migrations (version) VALUES (10)")
            connection.commit()
            return True
        except Exception:
            connection.rollback()
            raise


def check_database_ready(engine: Engine) -> None:
    """Validate an already initialized schema without changing its contents."""
    with engine.connect() as connection:
        tables = _tables(connection)
        versions = _applied_versions(connection, tables)
        if versions != list(range(1, CURRENT_SCHEMA_VERSION + 1)):
            raise MigrationRequired(
                "Database needs an explicit migration. Stop the API, "
                "back up the SQLite file, then run "
                "python -m app.cli.migrate --database <path>."
            )
        _verify_schema(connection)


def ensure_database_ready(engine: Engine) -> None:
    """Initialize an empty dev DB; never upgrade an existing legacy DB on startup."""
    with engine.connect() as connection:
        tables = _tables(connection)
    if not tables:
        # A fresh DB is safe to initialize; BEGIN IMMEDIATE handles startup races.
        migrate_database(engine)
    else:
        check_database_ready(engine)
