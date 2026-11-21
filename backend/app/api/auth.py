from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

from app.infrastructure.auth import (
    AuthenticationFailure,
    AuthenticationUnavailable,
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
