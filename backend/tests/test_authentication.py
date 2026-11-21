from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Annotated

import jwt
import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from app.api.auth import AuthError, auth_error_handler, require_organizer
from app.infrastructure.auth import JWT_AUDIENCE, JWT_ISSUER, Principal
from app.main import app

SECRET = "only-for-auth-tests-not-a-production-signing-secret-2026"


def claims(**overrides: object) -> dict[str, object]:
    now = datetime.now(UTC)
    values: dict[str, object] = {
        "sub": "participant-a",
        "role": "participant",
        "iat": now,
        "exp": now + timedelta(minutes=15),
        "iss": JWT_ISSUER,
        "aud": JWT_AUDIENCE,
    }
    values.update(overrides)
    return values


def token(*, secret: str = SECRET, algorithm: str = "HS256", **overrides: object) -> str:
    return jwt.encode(claims(**overrides), secret, algorithm=algorithm)


def bearer(value: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {value}"}


@pytest.fixture
def client(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[TestClient]:
    monkeypatch.setenv("LOCALLOOP_DATABASE_PATH", str(tmp_path / "auth.sqlite3"))
    monkeypatch.setenv("LOCALLOOP_JWT_SECRET", SECRET)
    with TestClient(app) as test_client:
        yield test_client


@pytest.mark.parametrize("role", ["organizer", "participant"])
def test_valid_jwt_resolves_verified_principal(client: TestClient, role: str) -> None:
    response = client.get(
        "/api/auth/me", headers=bearer(token(sub="user-123", role=role))
    )

    assert response.status_code == 200
    assert response.json() == {"id": "user-123", "role": role}


@pytest.mark.parametrize(
    "headers",
    [None, {}, {"Authorization": "Basic abc"}, {"Authorization": "Bearer"}],
)
def test_missing_or_invalid_authorization_header_returns_flat_401(
    client: TestClient, headers: dict[str, str] | None
) -> None:
    response = client.get("/api/auth/me", headers=headers)

    assert response.status_code == 401
    assert response.json() == {
        "code": "UNAUTHORIZED",
        "message": "Bearer access token is required",
    }
    assert response.headers["www-authenticate"] == "Bearer"


@pytest.mark.parametrize(
    "signed_token",
    [
        lambda: token(secret="incorrect-secret-which-is-at-least-32-chars"),
        lambda: "not-a-jwt",
        lambda: token(algorithm="HS384"),
        lambda: token(exp=datetime.now(UTC) - timedelta(minutes=1)),
        lambda: token(iat=datetime.now(UTC) + timedelta(days=1)),
        lambda: token(iss="some-other-issuer"),
        lambda: token(aud="some-other-api"),
        lambda: token(role="administrator"),
        lambda: token(sub=" "),
        lambda: token(sub="x" * 65),
    ],
)
def test_invalid_tokens_are_rejected_without_claim_disclosure(
    client: TestClient, signed_token: Callable[[], str]
) -> None:
    response = client.get("/api/auth/me", headers=bearer(signed_token()))

    assert response.status_code == 401
    assert response.json() == {
        "code": "UNAUTHORIZED",
        "message": "Invalid or expired access token",
    }
    assert response.headers["www-authenticate"] == "Bearer"


@pytest.mark.parametrize("missing", ["sub", "role", "iat", "exp", "iss", "aud"])
def test_required_claims_cannot_be_omitted(
    client: TestClient, missing: str
) -> None:
    payload = claims()
    del payload[missing]
    access_token = jwt.encode(payload, SECRET, algorithm="HS256")

    assert client.get("/api/auth/me", headers=bearer(access_token)).status_code == 401


@pytest.mark.parametrize("secret", [None, "too-short"])
def test_missing_or_weak_secret_disables_authentication_but_not_public_routes(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, secret: str | None
) -> None:
    if secret is None:
        monkeypatch.delenv("LOCALLOOP_JWT_SECRET")
    else:
        monkeypatch.setenv("LOCALLOOP_JWT_SECRET", secret)

    response = client.get("/api/auth/me", headers=bearer(token()))
    assert response.status_code == 503
    assert response.json() == {
        "code": "AUTH_UNAVAILABLE",
        "message": "Authentication is not configured",
    }
    assert client.get("/api/health").status_code == 200
    assert client.get("/api/events").status_code == 200


def test_unprotected_catalog_does_not_require_token(client: TestClient) -> None:
    assert client.get("/api/events").json() == {"items": []}


def test_organizer_only_dependency_checks_signed_role(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("LOCALLOOP_JWT_SECRET", SECRET)
    organizer_api = FastAPI()
    organizer_api.add_exception_handler(AuthError, auth_error_handler)

    @organizer_api.get("/test/organizer")
    def organizer_only(
        principal: Annotated[Principal, Depends(require_organizer)],
    ) -> dict[str, str]:
        return {"organizer_id": principal.user_id}

    with TestClient(organizer_api) as test_client:
        forbidden = test_client.get(
            "/test/organizer", headers=bearer(token(role="participant"))
        )
        assert forbidden.status_code == 403
        assert forbidden.json() == {
            "code": "FORBIDDEN",
            "message": "Organizer role is required",
        }
        assert test_client.get("/test/organizer").status_code == 401
        allowed = test_client.get(
            "/test/organizer", headers=bearer(token(role="organizer", sub="org-1"))
        )
        assert allowed.status_code == 200
        assert allowed.json() == {"organizer_id": "org-1"}


def test_runtime_openapi_describes_bearer_security(client: TestClient) -> None:
    spec = client.get("/openapi.json").json()
    operation = spec["paths"]["/api/auth/me"]["get"]

    assert operation["operationId"] == "get_authenticated_user"
    assert operation["security"] == [{"bearerAuth": []}]
    assert spec["components"]["securitySchemes"]["bearerAuth"]["scheme"] == "bearer"
    assert "security" not in spec["paths"]["/api/events"]["get"]
    assert "ApiError" in str(operation["responses"]["401"])
    assert spec["paths"]["/api/events/{event_id}/publish"]["post"]["security"] == [
        {"bearerAuth": []}
    ]
