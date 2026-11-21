import argparse
from getpass import getpass
from pathlib import Path

from app.application.accounts import AccountAlreadyExists, provision_organizer
from app.infrastructure.database import create_session_factory, create_sqlite_engine
from app.infrastructure.migrations import MigrationRequired, UnsupportedSchema, ensure_database_ready


def main() -> int:
    parser = argparse.ArgumentParser(description="Create a trusted LocalLoop organizer account")
    parser.add_argument("--database", required=True, type=Path)
    parser.add_argument("--email", required=True)
    args = parser.parse_args()

    password = getpass("Organizer password: ")
    confirmation = getpass("Confirm password: ")
    if password != confirmation:
        parser.error("Passwords do not match")

    engine = create_sqlite_engine(args.database)
    try:
        ensure_database_ready(engine)
        account = provision_organizer(
            create_session_factory(engine), args.email, password
        )
    except (AccountAlreadyExists, MigrationRequired, UnsupportedSchema, ValueError) as exc:
        parser.exit(1, f"Organizer creation failed: {exc}\n")
    finally:
        engine.dispose()
    print(f"Created organizer account {account.id}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
