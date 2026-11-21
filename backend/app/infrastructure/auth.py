from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from os import getenv

import jwt

JWT_ISSUER = "localloop"
JWT_AUDIENCE = "localloop-api"
ACCESS_TOKEN_LIFETIME = timedelta(hours=1)


class UserRole(StrEnum):
    PARTICIPANT = "participant"
    ORGANIZER = "organizer"


@dataclass(frozen=True)
class Principal:
    user_id: str
    role: UserRole


class AuthenticationFailure(Exception):
    pass


class AuthenticationUnavailable(Exception):
    pass


def issue_access_token(principal: Principal, *, now: datetime | None = None) -> str:
    secret = getenv("LOCALLOOP_JWT_SECRET")
    if secret is None or len(secret.encode("utf-8")) < 32:
        raise AuthenticationUnavailable("JWT issuance is not configured")

    issued_at = now if now is not None else datetime.now(UTC)
    if issued_at.tzinfo is None:
        issued_at = issued_at.replace(tzinfo=UTC)
    else:
        issued_at = issued_at.astimezone(UTC)
    return jwt.encode(
        {
            "sub": principal.user_id,
            "role": principal.role.value,
            "iat": issued_at,
            "exp": issued_at + ACCESS_TOKEN_LIFETIME,
            "iss": JWT_ISSUER,
            "aud": JWT_AUDIENCE,
        },
        secret,
        algorithm="HS256",
    )


def verify_access_token(token: str) -> Principal:
    secret = getenv("LOCALLOOP_JWT_SECRET")
    if secret is None or len(secret.encode("utf-8")) < 32:
        raise AuthenticationUnavailable("JWT verification is not configured")

    try:
        claims = jwt.decode(
            token,
            secret,
            algorithms=["HS256"],
            audience=JWT_AUDIENCE,
            issuer=JWT_ISSUER,
            options={"require": ["sub", "role", "iat", "exp", "iss", "aud"]},
        )
    except jwt.PyJWTError as exc:
        raise AuthenticationFailure("Invalid or expired access token") from exc

    user_id = claims.get("sub")
    role = claims.get("role")
    if (
        not isinstance(user_id, str)
        or not user_id
        or user_id != user_id.strip()
        or len(user_id) > 64
    ):
        raise AuthenticationFailure("Invalid or expired access token")
    try:
        verified_role = UserRole(role)
    except (TypeError, ValueError) as exc:
        raise AuthenticationFailure("Invalid or expired access token") from exc

    return Principal(user_id=user_id, role=verified_role)
