from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path
import re

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.domain.models import AuthRateLimit, Base, User
from app.infrastructure.database import create_session_factory, create_sqlite_engine
from app.infrastructure.migrations import (
    MigrationRequired, UnsupportedSchema, check_database_ready,
    migrate_database, CURRENT_SCHEMA_VERSION,
)
from app.infrastructure.rate_limits import (
    LOGIN_EMAIL_LIMIT, LOGIN_IP_LIMIT, REGISTER_IP_LIMIT,
    RateLimitExceeded, RateLimitRule, consume_rate_limits,
)
from app.main import app

SECRET = "test-only-auth-rate-limits-jwt-secret-2026-not-production"
PASSWORD = "long-unique-password-12345!"
NOW = datetime(2026, 11, 21, 12, tzinfo=UTC)


@pytest.fixture
def sessions(tmp_path: Path) -> Iterator[sessionmaker[Session]]:
    engine = create_sqlite_engine(tmp_path / "limits.sqlite3")
    migrate_database(engine)
    try:
        yield create_session_factory(engine)
    finally:
        engine.dispose()


@pytest.fixture
def api(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> Iterator[tuple[TestClient, sessionmaker[Session]]]:
    monkeypatch.setenv("LOCALLOOP_DATABASE_PATH", str(tmp_path / "api.sqlite3"))
    monkeypatch.setenv("LOCALLOOP_JWT_SECRET", SECRET)
    with TestClient(app) as client:
        yield client, app.state.sessions


def rule(scope: str = "test-ip", identity: str = "example", maximum: int = 2) -> RateLimitRule:
    return RateLimitRule(scope, identity, maximum, timedelta(minutes=5))


def test_limit_is_atomic_and_returns_seconds_to_retry(
    sessions: sessionmaker[Session],
) -> None:
    for _ in range(2):
        consume_rate_limits(sessions, [rule()], now=NOW)
    with pytest.raises(RateLimitExceeded) as error:
        consume_rate_limits(sessions, [rule()], now=NOW + timedelta(seconds=1))
    assert error.value.retry_after == 299

    with sessions() as session:
        counter = session.scalar(select(AuthRateLimit))
        assert counter.hits == 2
    with pytest.raises(RateLimitExceeded) as error:
        consume_rate_limits(sessions, [rule()], now=NOW + timedelta(seconds=299))
    assert error.value.retry_after == 1


def test_window_expires_and_old_counters_are_purged(
    sessions: sessionmaker[Session],
) -> None:
    consume_rate_limits(sessions, [rule(identity="first")], now=NOW)
    consume_rate_limits(sessions, [rule(identity="first")], now=NOW)
    with pytest.raises(RateLimitExceeded):
        consume_rate_limits(sessions, [rule(identity="first")], now=NOW)

    consume_rate_limits(sessions, [rule(identity="second")], now=NOW + timedelta(minutes=5))
    with sessions() as session:
        assert session.scalar(select(func.count(AuthRateLimit.scope))) == 1

    consume_rate_limits(sessions, [rule(identity="first")], now=NOW + timedelta(minutes=6))
    with sessions() as session:
        counters = session.scalars(select(AuthRateLimit)).all()
        assert len(counters) == 2
        assert sorted(counter.hits for counter in counters) == [1, 1]


def test_rules_are_isolated_by_scope_and_identity(
    sessions: sessionmaker[Session],
) -> None:
    for identity in ("one", "two"):
        for scope in ("login-ip", "register-ip"):
            consume_rate_limits(sessions, [rule(scope, identity, 1)], now=NOW)
    with sessions() as session:
        assert session.scalar(select(func.count(AuthRateLimit.scope))) == 4
    with pytest.raises(RateLimitExceeded):
        consume_rate_limits(sessions, [rule("login-ip", "one", 1)], now=NOW)


def test_combined_limits_do_not_charge_other_rules_when_blocked(
    sessions: sessionmaker[Session],
) -> None:
    ip = rule("login-ip", "shared", 5)
    email = rule("login-email", "person@example.com", 1)
    consume_rate_limits(sessions, [ip, email], now=NOW)
    with pytest.raises(RateLimitExceeded):
        consume_rate_limits(sessions, [ip, email], now=NOW)
    with sessions() as session:
        assert sorted(c.hits for c in session.scalars(select(AuthRateLimit))) == [1, 1]
    consume_rate_limits(sessions, [ip], now=NOW)
    with sessions() as session:
        assert sorted(c.hits for c in session.scalars(select(AuthRateLimit))) == [1, 2]


def test_hashed_keys_do_not_store_raw_email_or_address(
    sessions: sessionmaker[Session],
) -> None:
    email = "confidential.person@example.com"
    address = "203.0.113.34"
    consume_rate_limits(sessions, [
        rule("login-email", email), rule("login-ip", address),
    ], now=NOW)
    with sessions() as session:
        records = list(session.scalars(select(AuthRateLimit)))
        assert len(records) == 2
        assert records[0].identity_hash != records[1].identity_hash
        for record in records:
            assert re.fullmatch("[0-9a-f]{64}", record.identity_hash)
            assert email not in str(record.__dict__)
            assert address not in str(record.__dict__)


def test_concurrent_auth_requests_cannot_exceed_limit(
    sessions: sessionmaker[Session],
) -> None:
    def try_request(_: int) -> bool:
        try:
            consume_rate_limits(sessions, [rule(maximum=3)], now=NOW)
            return True
        except RateLimitExceeded:
            return False

    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(try_request, range(12)))
    assert results.count(True) == 3
    assert results.count(False) == 9
    with sessions() as session:
        assert session.scalar(select(AuthRateLimit.hits)) == 3


def test_rate_limit_survives_reopening_sqlite_connection(tmp_path: Path) -> None:
    path = tmp_path / "persistent.sqlite3"
    first = create_sqlite_engine(path)
    try:
        migrate_database(first)
        consume_rate_limits(create_session_factory(first), [rule(maximum=1)], now=NOW)
    finally:
        first.dispose()

    second = create_sqlite_engine(path)
    try:
        check_database_ready(second)
        with pytest.raises(RateLimitExceeded):
            consume_rate_limits(create_session_factory(second), [rule(maximum=1)], now=NOW)
    finally:
        second.dispose()


@pytest.mark.parametrize("bad_rule", [
    RateLimitRule("", "key", 2, timedelta(minutes=1)),
    RateLimitRule("scope", "", 2, timedelta(minutes=1)),
    RateLimitRule("scope", "key", 0, timedelta(minutes=1)),
    RateLimitRule("scope", "key", 2, timedelta(0)),
    RateLimitRule("too-long-" * 5, "key", 2, timedelta(minutes=1)),
])
def test_invalid_rate_limit_rule_is_rejected_before_writing(
    sessions: sessionmaker[Session], bad_rule: RateLimitRule,
) -> None:
    with pytest.raises(ValueError):
        consume_rate_limits(sessions, [bad_rule], now=NOW)
    with sessions() as session:
        assert session.scalar(select(func.count(AuthRateLimit.scope))) == 0


def test_duplicate_rules_cannot_double_charge(sessions: sessionmaker[Session]) -> None:
    with pytest.raises(ValueError):
        consume_rate_limits(sessions, [rule(), rule()], now=NOW)
    with sessions() as session:
        assert session.scalar(select(func.count(AuthRateLimit.scope))) == 0


def test_login_rate_limit_returns_429_with_retry_after(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, sessions = api
    for _ in range(LOGIN_EMAIL_LIMIT):
        response = client.post("/api/auth/login", json={
            "email": "missing@example.com", "password": PASSWORD,
        })
        assert response.status_code == 401
    response = client.post("/api/auth/login", json={
        "email": "MISSING@example.com", "password": PASSWORD,
    })
    assert response.status_code == 429
    assert response.json() == {
        "code": "RATE_LIMITED", "message": "Too many requests. Try again later.",
    }
    assert 1 <= int(response.headers["retry-after"]) <= 15 * 60
    with sessions() as session:
        assert session.scalar(select(func.count(User.id))) == 0
        counts = {counter.scope: counter.hits for counter in session.scalars(select(AuthRateLimit))}
        assert counts == {"login-ip": LOGIN_EMAIL_LIMIT, "login-email": LOGIN_EMAIL_LIMIT}


def test_ip_login_limit_across_different_emails(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, sessions = api
    for i in range(LOGIN_IP_LIMIT):
        response = client.post("/api/auth/login", json={
            "email": f"missing{i}@example.com", "password": PASSWORD,
        })
        assert response.status_code == 401
    response = client.post("/api/auth/login", json={
        "email": "another@example.com", "password": PASSWORD,
    })
    assert response.status_code == 429
    with sessions() as session:
        assert session.scalar(select(AuthRateLimit.hits).where(AuthRateLimit.scope == "login-ip")) == LOGIN_IP_LIMIT


def test_registration_limited_without_trusting_forwarded_header(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, sessions = api
    for i in range(REGISTER_IP_LIMIT):
        response = client.post(
            "/api/auth/register",
            json={"email": f"new{i}@example.com", "password": PASSWORD},
            headers={"X-Forwarded-For": f"203.0.113.{i + 1}"},
        )
        assert response.status_code == 201
    response = client.post("/api/auth/register", json={
        "email": "one-too-many@example.com", "password": PASSWORD,
    })
    assert response.status_code == 429
    assert int(response.headers["retry-after"]) > 0
    with sessions() as session:
        assert session.scalar(select(func.count(User.id))) == REGISTER_IP_LIMIT
        assert session.scalar(select(AuthRateLimit.hits).where(AuthRateLimit.scope == "register-ip")) == REGISTER_IP_LIMIT


def test_invalid_payloads_do_not_charge_rate_limit(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, sessions = api
    for _ in range(REGISTER_IP_LIMIT + 3):
        assert client.post("/api/auth/register", json={
            "email": "invalid", "password": "short",
        }).status_code == 422
    response = client.post("/api/auth/register", json={
        "email": "valid@example.com", "password": PASSWORD,
    })
    assert response.status_code == 201
    with sessions() as session:
        assert session.scalar(select(AuthRateLimit.hits)) == 1


def test_runtime_openapi_describes_429_for_public_auth(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    spec = api[0].get("/openapi.json").json()
    for route in ("/api/auth/register", "/api/auth/login"):
        operation = spec["paths"][route]["post"]
        assert "429" in operation["responses"]
        assert "ApiError" in str(operation["responses"]["429"])


def test_explicit_migration_upgrades_version_one_database_without_data_loss(tmp_path: Path) -> None:
    path = tmp_path / "previous.sqlite3"
    engine = create_sqlite_engine(path)
    try:
        version_one = [table for table in Base.metadata.tables.values() if table.name not in {"auth_rate_limits", "interest_questions", "interest_responses"}]
        with engine.begin() as conn:
            Base.metadata.create_all(conn, tables=version_one)
            conn.exec_driver_sql("CREATE TABLE schema_migrations (version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)")
            conn.exec_driver_sql("INSERT INTO schema_migrations (version) VALUES (1)")
            conn.exec_driver_sql("INSERT INTO events (id,title,capacity,status,waitlist_enabled) VALUES (7,'Keep this event',2,'published',0)")
        with pytest.raises(MigrationRequired):
            check_database_ready(engine)
        assert migrate_database(engine) is True
        assert migrate_database(engine) is False
        check_database_ready(engine)
        with engine.connect() as conn:
            assert conn.exec_driver_sql("SELECT version FROM schema_migrations ORDER BY version").fetchall() == [(v,) for v in range(1, CURRENT_SCHEMA_VERSION + 1)]
            assert conn.exec_driver_sql("SELECT title FROM events WHERE id=7").scalar_one() == "Keep this event"
            assert "auth_rate_limits" in set(Base.metadata.tables)
        with create_session_factory(engine)() as session:
            assert session.scalar(select(func.count(AuthRateLimit.scope))) == 0
    finally:
        engine.dispose()


def test_invalid_version_one_upgrade_rolls_back_version_two_stamp(tmp_path: Path) -> None:
    path = tmp_path / "broken.sqlite3"
    engine = create_sqlite_engine(path)
    try:
        version_one = [table for table in Base.metadata.tables.values() if table.name not in {"auth_rate_limits", "interest_questions", "interest_responses"}]
        with engine.begin() as conn:
            Base.metadata.create_all(conn, tables=version_one)
            conn.exec_driver_sql("CREATE TABLE schema_migrations (version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)")
            conn.exec_driver_sql("INSERT INTO schema_migrations (version) VALUES (1)")
            conn.exec_driver_sql("CREATE TABLE auth_rate_limits (scope VARCHAR(32) PRIMARY KEY)")
        with pytest.raises(UnsupportedSchema, match="auth_rate_limits"):
            migrate_database(engine)
        with engine.connect() as conn:
            assert conn.exec_driver_sql("SELECT version FROM schema_migrations").fetchall() == [(1,)]
    finally:
        engine.dispose()


def test_successful_login_counts_and_can_be_rate_limited(
    api: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, _ = api
    assert client.post("/api/auth/register", json={
        "email": "member@example.com", "password": PASSWORD,
    }).status_code == 201
    valid = {"email": "member@example.com", "password": PASSWORD}
    assert client.post("/api/auth/login", json=valid).status_code == 200
    for _ in range(LOGIN_EMAIL_LIMIT - 1):
        assert client.post("/api/auth/login", json={
            "email": "MEMBER@EXAMPLE.COM", "password": "wrong-password-123",
        }).status_code == 401
    assert client.post("/api/auth/login", json=valid).status_code == 429


def test_blocked_login_does_not_run_password_verifier(
    api: tuple[TestClient, sessionmaker[Session]], monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, sessions = api
    for _ in range(LOGIN_EMAIL_LIMIT):
        assert client.post("/api/auth/login", json={
            "email": "absent@example.com", "password": PASSWORD,
        }).status_code == 401

    def never_verify(*_args, **_kwargs):
        raise AssertionError("Rate limited request must not run Argon2")

    monkeypatch.setattr("app.api.auth.authenticate_account", never_verify)
    blocked = client.post("/api/auth/login", json={
        "email": "absent@example.com", "password": PASSWORD,
    })
    assert blocked.status_code == 429
    with sessions() as session:
        assert session.scalar(select(AuthRateLimit.hits).where(AuthRateLimit.scope == "login-ip")) == LOGIN_EMAIL_LIMIT


def test_api_startup_refuses_unmigrated_version_one_database(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    path = tmp_path / "version-one.sqlite3"
    engine = create_sqlite_engine(path)
    try:
        version_one = [
            table for table in Base.metadata.tables.values()
            if table.name not in {"auth_rate_limits", "interest_questions", "interest_responses"}
        ]
        with engine.begin() as conn:
            Base.metadata.create_all(conn, tables=version_one)
            conn.exec_driver_sql(
                "CREATE TABLE schema_migrations ("
                "version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)"
            )
            conn.exec_driver_sql("INSERT INTO schema_migrations (version) VALUES (1)")
        monkeypatch.setenv("LOCALLOOP_DATABASE_PATH", str(path))
        with pytest.raises(MigrationRequired):
            with TestClient(app):
                pass
        with engine.connect() as conn:
            assert conn.exec_driver_sql(
                "SELECT version FROM schema_migrations ORDER BY version"
            ).fetchall() == [(1,)]
        migrate_database(engine)
        with TestClient(app) as client:
            assert client.get("/api/health").status_code == 200
    finally:
        engine.dispose()
