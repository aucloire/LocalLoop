from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, EmailStr, Field, SecretStr
from sqlalchemy.orm import Session, sessionmaker

from app.api.events import get_sessions
from app.application.accounts import (
    AccountAlreadyExists,
    InvalidCredentials,
    authenticate_account,
    register_account,
)

from app.domain.models import User
from app.infrastructure.auth import (
    AuthenticationFailure,
    AuthenticationUnavailable,
    ACCESS_TOKEN_LIFETIME,
    issue_access_token,
    Principal,
    UserRole,
    verify_access_token,
)

router = APIRouter(prefix="/api/auth", tags=["Authentication"])
bearer_scheme = HTTPBearer(auto_error=False, scheme_name="bearerAuth")


class AuthError(Exception):
    def __init__(self, status_code: int, code: str, message: str) -> None:
        self.status_code = status_code
        self.code = code
        self.message = message


async def auth_error_handler(_request: Request, exc: AuthError) -> JSONResponse:
    headers = {"WWW-Authenticate": "Bearer"} if exc.status_code == 401 else None
    return JSONResponse(
        status_code=exc.status_code,
        content={"code": exc.code, "message": exc.message},
        headers=headers,
    )


def get_current_principal(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None, Depends(bearer_scheme)
    ],
) -> Principal:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AuthError(401, "UNAUTHORIZED", "Bearer access token is required")
    try:
        return verify_access_token(credentials.credentials)
    except AuthenticationFailure as exc:
        raise AuthError(401, "UNAUTHORIZED", "Invalid or expired access token") from exc
    except AuthenticationUnavailable as exc:
        raise AuthError(503, "AUTH_UNAVAILABLE", "Authentication is not configured") from exc


def require_organizer(
    principal: Annotated[Principal, Depends(get_current_principal)],
) -> Principal:
    if principal.role != UserRole.ORGANIZER:
        raise AuthError(403, "FORBIDDEN", "Organizer role is required")
    return principal


def require_organizer_account(
    principal: Annotated[Principal, Depends(get_current_principal)],
    sessions: Annotated[sessionmaker[Session], Depends(get_sessions)],
) -> Principal:
    with sessions() as session:
        account = session.get(User, principal.user_id)
        if account is None or account.role != principal.role.value:
            raise AuthError(401, "UNAUTHORIZED", "Invalid or expired access token")
    if principal.role != UserRole.ORGANIZER:
        raise AuthError(403, "FORBIDDEN", "Organizer role is required")
    return principal


class ApiError(BaseModel):
    code: str
    message: str


class IdentityResponse(BaseModel):
    id: str
    role: Literal["participant", "organizer"]


@router.get(
    "/me",
    response_model=IdentityResponse,
    operation_id="get_authenticated_user",
    responses={
        401: {"model": ApiError, "description": "Missing or invalid credentials"},
        503: {"model": ApiError, "description": "Authentication is not configured"},
    },
)
def get_authenticated_user(
    principal: Annotated[Principal, Depends(get_current_principal)],
) -> IdentityResponse:
    return IdentityResponse(id=principal.user_id, role=principal.role.value)


class RegistrationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: SecretStr = Field(min_length=12, max_length=128)


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: SecretStr = Field(min_length=1, max_length=128)


class AccountResponse(BaseModel):
    id: str
    email: EmailStr
    role: Literal["participant"]


class AccessTokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int


@router.post(
    "/register",
    status_code=201,
    response_model=AccountResponse,
    operation_id="register_account",
    responses={409: {"model": ApiError}},
)
def register_new_account(
    body: RegistrationRequest,
    sessions: Annotated[sessionmaker[Session], Depends(get_sessions)],
) -> AccountResponse:
    try:
        account = register_account(sessions, body.email, body.password.get_secret_value())
    except AccountAlreadyExists as exc:
        raise AuthError(409, "ACCOUNT_EXISTS", "Account already exists") from exc
    return AccountResponse(id=account.id, email=account.email, role="participant")


@router.post(
    "/login",
    response_model=AccessTokenResponse,
    operation_id="login_account",
    responses={
        401: {"model": ApiError, "description": "Invalid email or password"},
        503: {"model": ApiError, "description": "Authentication is not configured"},
    },
)
def login_to_account(
    body: LoginRequest,
    sessions: Annotated[sessionmaker[Session], Depends(get_sessions)],
) -> AccessTokenResponse:
    try:
        principal = authenticate_account(sessions, body.email, body.password.get_secret_value())
    except InvalidCredentials as exc:
        raise AuthError(401, "UNAUTHORIZED", "Invalid email or password") from exc
    try:
        token = issue_access_token(principal)
    except AuthenticationUnavailable as exc:
        raise AuthError(503, "AUTH_UNAVAILABLE", "Authentication is not configured") from exc
    return AccessTokenResponse(
        access_token=token,
        expires_in=int(ACCESS_TOKEN_LIFETIME.total_seconds()),
    )
