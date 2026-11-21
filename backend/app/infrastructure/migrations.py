"""Explicit, transactional SQLite schema upgrades for LocalLoop.

The initial migration adopts databases created before migration tracking existed.
Future schema changes should add a new numbered migration, not edit this one.
"""

from sqlalchemy import Connection, Engine, inspect

from app.domain.models import Base

CURRENT_SCHEMA_VERSION = 1
VERSION_TABLE = "schema_migrations"

# Only these Event columns were introduced after its original SQLite table.
# Inline CHECK on a newly-added event_format preserves its allowed values.
REQUIRED_UNIQUE_KEYS = {
    "users": {("email",)},
    "reconfirmations": {("registration_id",)},
    "attendance_records": {("event_id", "participant_id"), ("registration_id",)},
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


def _verify_schema(connection: Connection) -> None:
    inspector = inspect(connection)
    tables = set(inspector.get_table_names())
    for name, table in Base.metadata.tables.items():
        if name not in tables:
            raise UnsupportedSchema(f"Missing LocalLoop table: {name}")
        present = _columns(connection, name)
        absent = {column.name for column in table.columns} - present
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


def _upgrade_unversioned(connection: Connection, tables: set[str]) -> None:
    known_tables = set(Base.metadata.tables)
    if tables and not (tables & known_tables):
        raise UnsupportedSchema("Database contains tables but no LocalLoop schema")
    if ("events" in tables) != ("registrations" in tables):
        raise UnsupportedSchema("Incomplete legacy event/registration schema")

    for name in tables & known_tables:
        expected = {column.name for column in Base.metadata.tables[name].columns}
        allowed_missing = set(LEGACY_EVENT_ADDITIONS) if name == "events" else set()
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
    Base.metadata.create_all(connection, checkfirst=True)
    # create_all skips indexes when the legacy table already existed.
    for table in Base.metadata.tables.values():
        for index in table.indexes:
            index.create(connection, checkfirst=True)

    violations = connection.exec_driver_sql("PRAGMA foreign_key_check").fetchall()
    if violations:
        raise UnsupportedSchema("Existing records violate foreign-key constraints")
    _verify_schema(connection)


def migrate_database(engine: Engine) -> bool:
    """Apply pending migrations atomically. Returns True if a change was made."""
    with engine.connect() as connection:
        try:
            # SQLite DDL participates in rollback only with an explicit BEGIN.
            connection.exec_driver_sql("BEGIN IMMEDIATE")
            tables = _tables(connection)
            versions = _applied_versions(connection, tables)
            if versions == [CURRENT_SCHEMA_VERSION]:
                _verify_schema(connection)
                connection.commit()
                return False
            if versions:
                raise UnsupportedSchema(
                    f"Unsupported schema history {versions}; expected [1]"
                )

            # The version table might predate this migration, but must not
            # contain unknown columns or rows; avoid silently stamping it.
            _upgrade_unversioned(connection, tables - {VERSION_TABLE})
            connection.exec_driver_sql(
                "CREATE TABLE IF NOT EXISTS schema_migrations ("
                "version INTEGER PRIMARY KEY, "
                "applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)"
            )
            connection.exec_driver_sql(
                "INSERT INTO schema_migrations (version) VALUES (?)",
                (CURRENT_SCHEMA_VERSION,),
            )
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
        if versions != [CURRENT_SCHEMA_VERSION]:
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
