"""Explicit LocalLoop SQLite schema migration command."""

import argparse
from pathlib import Path

from app.infrastructure.database import create_sqlite_engine
from app.infrastructure.migrations import (
    CURRENT_SCHEMA_VERSION,
    MigrationRequired,
    UnsupportedSchema,
    check_database_ready,
    migrate_database,
)


def main() -> int:
    parser = argparse.ArgumentParser(description="Upgrade a stopped LocalLoop SQLite database")
    parser.add_argument("--database", type=Path, required=True)
    parser.add_argument(
        "--check", action="store_true", help="Check schema without making changes"
    )
    args = parser.parse_args()
    if args.check and not args.database.is_file():
        parser.exit(1, "Database check failed: file does not exist\n")
    engine = create_sqlite_engine(args.database)
    try:
        if args.check:
            check_database_ready(engine)
            print(f"Schema is ready (version {CURRENT_SCHEMA_VERSION})")
        else:
            changed = migrate_database(engine)
            action = "Upgraded" if changed else "Already current"
            print(f"{action}: schema version {CURRENT_SCHEMA_VERSION}")
    except (MigrationRequired, UnsupportedSchema) as exc:
        parser.exit(1, f"Database migration failed: {exc}\n")
    finally:
        engine.dispose()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
