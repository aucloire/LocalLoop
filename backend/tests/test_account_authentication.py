from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.application.accounts import (
    InvalidCredentials,
    authenticate_account,
    normalize_email,
)
from app.domain.models import User
from app.infrastructure.auth import (
    JWT_AUDIENCE,
    JWT_ISSUER,
    Principal,
    UserRole,
    issue_access_token,
    verify_access_token,
    AuthenticationFailure,
)
from app.main import app

SECRET = "a-strong-test-only-jwt-secret-that-is-not-used-for-production"
PASSWORD = "long-unique-passphrase-123!"


@pytest.fixture
def accounts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[tuple[TestClient, sessionmaker[Session]]]:
    monkeypatch.setenv("LOCALLOOP_DATABASE_PATH", str(tmp_path / "accounts.sqlite3"))
    monkeypatch.setenv("LOCALLOOP_JWT_SECRET", SECRET)
    with TestClient(app) as client:
        yield client, app.state.sessions


def register(client: TestClient, email: str = "Person@Example.com"):
    return client.post("/api/auth/register", json={"email": email, "password": PASSWORD})


def login(client: TestClient, email: str = "person@example.com", password: str = PASSWORD):
    return client.post("/api/auth/login", json={"email": email, "password": password})


def test_registration_creates_participant_with_normalized_email_and_id(
    accounts: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, sessions = accounts
    response = register(client)

    assert response.status_code == 201
    identity = response.json()
    assert identity == {"id": identity["id"], "email": "person@example.com", "role": "participant"}
    assert len(identity["id"]) == 36
    with sessions() as session:
        user = session.get(User, identity["id"])
        assert user is not None
        assert user.email == "person@example.com"
        assert user.role == UserRole.PARTICIPANT.value
        assert user.password_hash.startswith("$argon2id$")
        assert user.password_hash != PASSWORD
        assert user.created_at is not None


def test_register_does_not_expose_secret_or_hash(accounts: tuple[TestClient, sessionmaker[Session]]) -> None:
    response = register(accounts[0])
    assert response.status_code == 201
    assert "password" not in response.text.lower()
    assert "argon2" not in response.text.lower()


def test_case_insensitive_duplicate_registration_returns_conflict(
    accounts: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, sessions = accounts
    assert register(client).status_code == 201

    duplicate = register(client, "PERSON@example.COM")

    assert duplicate.status_code == 409
    assert duplicate.json() == {"code": "ACCOUNT_EXISTS", "message": "Account already exists"}
    with sessions() as session:
        assert len(session.scalars(select(User)).all()) == 1


@pytest.mark.parametrize("password", ["short", "", "A" * 129])
def test_password_policy_rejected_at_api_boundary(
    accounts: tuple[TestClient, sessionmaker[Session]], password: str
) -> None:
    response = accounts[0].post(
        "/api/auth/register", json={"email": "person@example.com", "password": password}
    )
    assert response.status_code == 422


@pytest.mark.parametrize("email", ["not-an-email", "abc@", "@example.com"])
def test_invalid_email_rejected(accounts: tuple[TestClient, sessionmaker[Session]], email: str) -> None:
    response = register(accounts[0], email)
    assert response.status_code == 422


def test_public_registration_can_choose_organizer_role(
    accounts: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, sessions = accounts
    response = client.post(
        "/api/auth/register",
        json={"email": "org@example.com", "password": PASSWORD, "role": "organizer"},
    )
    assert response.status_code == 201
    identity = response.json()
    assert identity["role"] == "organizer"
    with sessions() as session:
        assert session.get(User, identity["id"]).role == "organizer"
    login_response = login(client, "org@example.com")
    assert login_response.status_code == 200
    principal = verify_access_token(login_response.json()["access_token"])
    assert principal == Principal(user_id=identity["id"], role=UserRole.ORGANIZER)
    assert client.get("/api/auth/me", headers={
        "Authorization": f"Bearer {login_response.json()['access_token']}"
    }).json() == {"id": identity["id"], "role": "organizer"}


def test_cannot_change_role_by_registering_same_email_again(
    accounts: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, sessions = accounts
    participant = register(client).json()
    response = client.post("/api/auth/register", json={
        "email": "PERSON@example.com", "password": PASSWORD, "role": "organizer",
    })
    assert response.status_code == 409
    with sessions() as session:
        assert session.get(User, participant["id"]).role == "participant"


@pytest.mark.parametrize("invalid", ["admin", "both", "", "PARTICIPANT", None, ["organizer"]])
def test_role_must_be_one_of_two_supported_values(
    accounts: tuple[TestClient, sessionmaker[Session]], invalid: object,
) -> None:
    response = accounts[0].post("/api/auth/register", json={
        "email": "choice@example.com", "password": PASSWORD, "role": invalid,
    })
    assert response.status_code == 422


def test_successful_login_returns_signed_access_token_for_created_user(
    accounts: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, _ = accounts
    user_id = register(client).json()["id"]

    response = login(client, email="PERSON@EXAMPLE.COM")

    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == 3600
    assert set(body) == {"access_token", "token_type", "expires_in"}
    assert verify_access_token(body["access_token"]) == Principal(
        user_id=user_id, role=UserRole.PARTICIPANT
    )
    claims = jwt.decode(body["access_token"], SECRET, algorithms=["HS256"], audience=JWT_AUDIENCE, issuer=JWT_ISSUER)
    assert "password" not in claims and "email" not in claims
    identity = client.get(
        "/api/auth/me", headers={"Authorization": f"Bearer {body['access_token']}"}
    )
    assert identity.status_code == 200
    assert identity.json() == {"id": user_id, "role": "participant"}


@pytest.mark.parametrize("email,password", [
    ("person@example.com", "wrong-password-123"),
    ("missing@example.com", PASSWORD),
])
def test_login_rejects_invalid_credentials_without_disclosing_account_presence(
    accounts: tuple[TestClient, sessionmaker[Session]], email: str, password: str
) -> None:
    client, _ = accounts
    register(client)
    response = login(client, email, password)
    assert response.status_code == 401
    assert response.json() == {"code": "UNAUTHORIZED", "message": "Invalid email or password"}


def test_login_fails_closed_without_signing_secret(
    accounts: tuple[TestClient, sessionmaker[Session]], monkeypatch: pytest.MonkeyPatch
) -> None:
    client, _ = accounts
    register(client)
    monkeypatch.delenv("LOCALLOOP_JWT_SECRET")

    response = login(client)
    assert response.status_code == 503
    assert response.json() == {"code": "AUTH_UNAVAILABLE", "message": "Authentication is not configured"}


def test_login_rejects_weak_signing_secret(
    accounts: tuple[TestClient, sessionmaker[Session]], monkeypatch: pytest.MonkeyPatch
) -> None:
    client, _ = accounts
    register(client)
    monkeypatch.setenv("LOCALLOOP_JWT_SECRET", "weak")
    assert login(client).status_code == 503


def test_login_does_not_create_accounts(
    accounts: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, sessions = accounts
    assert login(client, "missing@example.com").status_code == 401
    with sessions() as session:
        assert session.scalars(select(User)).all() == []


def test_issued_token_is_time_limited(accounts: tuple[TestClient, sessionmaker[Session]]) -> None:
    now = datetime(2026, 11, 21, 10, tzinfo=UTC)
    principal = Principal(user_id="participant-id", role=UserRole.PARTICIPANT)
    token = issue_access_token(principal, now=now)
    claims = jwt.decode(
        token, SECRET, algorithms=["HS256"], audience=JWT_AUDIENCE, issuer=JWT_ISSUER,
        options={"verify_exp": False, "verify_iat": False},
    )
    assert claims["exp"] - claims["iat"] == int(timedelta(hours=1).total_seconds())
    with pytest.raises(AuthenticationFailure):
        verify_access_token(token)


def test_authentication_service_returns_verified_role(
    accounts: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, sessions = accounts
    user_id = register(client).json()["id"]
    assert authenticate_account(sessions, "PERSON@EXAMPLE.COM", PASSWORD) == Principal(
        user_id=user_id, role=UserRole.PARTICIPANT
    )
    with pytest.raises(InvalidCredentials):
        authenticate_account(sessions, "PERSON@EXAMPLE.COM", "incorrect")


def test_email_normalizer_rejects_bad_service_input() -> None:
    with pytest.raises(ValueError):
        normalize_email("invalid")


def test_different_accounts_get_distinct_salted_hashes(
    accounts: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, sessions = accounts
    assert register(client).status_code == 201
    assert register(client, "another@example.com").status_code == 201
    with sessions() as session:
        hashes = [user.password_hash for user in session.scalars(select(User).order_by(User.id))]
    assert len(set(hashes)) == 2


def test_concurrent_duplicate_registrations_create_only_one_account(
    accounts: tuple[TestClient, sessionmaker[Session]],
) -> None:
    _, sessions = accounts
    from app.application.accounts import AccountAlreadyExists, register_account

    def attempt(_: int) -> bool:
        try:
            register_account(sessions, "duplicate@example.com", PASSWORD)
            return True
        except AccountAlreadyExists:
            return False

    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(attempt, range(4)))
    assert results.count(True) == 1
    assert results.count(False) == 3
    with sessions() as session:
        assert len(session.scalars(select(User)).all()) == 1


def test_auth_endpoints_appear_in_generated_openapi(
    accounts: tuple[TestClient, sessionmaker[Session]],
) -> None:
    spec = accounts[0].get("/openapi.json").json()
    assert spec["paths"]["/api/auth/register"]["post"]["operationId"] == "register_account"
    assert spec["paths"]["/api/auth/login"]["post"]["operationId"] == "login_account"
    assert "security" not in spec["paths"]["/api/auth/login"]["post"]
    assert "security" not in spec["paths"]["/api/auth/register"]["post"]
    assert "password_hash" not in str(spec)
