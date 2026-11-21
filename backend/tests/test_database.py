from pathlib import Path

from sqlalchemy import text

from app.infrastructure.database import create_session_factory, create_sqlite_engine


def test_sqlite_session_uses_persistent_storage_and_foreign_keys(tmp_path: Path) -> None:
    database_path = tmp_path / "local-data" / "localloop.sqlite3"
    engine = create_sqlite_engine(database_path)

    try:
        sessions = create_session_factory(engine)

        with sessions() as session:
            assert session.execute(text("SELECT 1")).scalar_one() == 1
            assert session.execute(text("PRAGMA foreign_keys")).scalar_one() == 1

        assert database_path.is_file()
    finally:
        engine.dispose()
