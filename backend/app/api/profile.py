"""Authenticated account profile; never changes the single stored role."""
from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator
from sqlalchemy.orm import Session, sessionmaker

from app.api.auth import ApiError, AuthError, get_current_principal
from app.api.events import get_sessions
from app.domain.models import User
from app.infrastructure.auth import Principal

router = APIRouter(prefix="/api/users", tags=["Profiles"])


class ProfileResponse(BaseModel):
    id: str
    email: EmailStr
    full_name: str | None
    role: Literal["participant", "organizer"]


class ProfileUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str | None = Field(max_length=120)

    @field_validator("full_name")
    @classmethod
    def validate_name(cls, value: str | None) -> str | None:
        if value is not None:
            value = value.strip()
            if not value:
                raise ValueError("Full name must not be blank")
        return value


def verified_account(session: Session, principal: Principal) -> User:
    account = session.get(User, principal.user_id)
    if account is None or account.role != principal.role.value:
        raise AuthError(401, "UNAUTHORIZED", "Invalid or expired access token")
    return account


def profile_response(account: User) -> ProfileResponse:
    return ProfileResponse(id=account.id, email=account.email, full_name=account.full_name, role=account.role)


@router.get("/me", response_model=ProfileResponse, operation_id="get_my_profile",
            responses={401: {"model": ApiError}})
def get_my_profile(
    principal: Annotated[Principal, Depends(get_current_principal)],
    sessions: Annotated[sessionmaker[Session], Depends(get_sessions)],
) -> ProfileResponse:
    with sessions() as session:
        return profile_response(verified_account(session, principal))


@router.patch("/me", response_model=ProfileResponse, operation_id="update_my_profile",
              responses={401: {"model": ApiError}})
def update_my_profile(
    body: ProfileUpdateRequest,
    principal: Annotated[Principal, Depends(get_current_principal)],
    sessions: Annotated[sessionmaker[Session], Depends(get_sessions)],
) -> ProfileResponse:
    with sessions.begin() as session:
        account = verified_account(session, principal)
        account.full_name = body.full_name
        session.flush()
        return profile_response(account)
