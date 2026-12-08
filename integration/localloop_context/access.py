from asyncio import timeout
from collections import deque
from time import monotonic
from typing import Annotated, Literal

import httpx
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field, ValidationError


class Identity(BaseModel):
    id: str = Field(min_length=1, max_length=128)
    role: Literal["organizer", "participant"]


class RequestLimits:
    def __init__(self) -> None:
        self.auth_calls = deque()
        self.requests = deque()

    def check(self, user_id: str | None = None) -> None:
        now = monotonic()
        entries = self.auth_calls if user_id is None else self.requests
        while entries and entries[0][0] <= now - 60:
            entries.popleft()
        if len(entries) >= (120 if user_id is None else 25) or (
            user_id is not None and sum(uid == user_id for _, uid in entries) >= 15
        ):
            raise HTTPException(429, "Integration request limit reached", headers={"Retry-After": "60"})
        entries.append((now, user_id))


bearer = HTTPBearer(auto_error=False)


async def require_identity(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> Identity:
    if credentials is None or len(credentials.credentials) > 4096:
        raise HTTPException(401, "LocalLoop login required", headers={"WWW-Authenticate": "Bearer"})
    request.app.state.limits.check()
    try:
        async with timeout(3):
            response = await request.app.state.upstream.get(
                f"{request.app.state.settings.localloop_base_url}/api/auth/me",
                headers={"Authorization": f"Bearer {credentials.credentials}"},
            )
    except (TimeoutError, httpx.RequestError):
        raise HTTPException(503, "LocalLoop authentication unavailable") from None
    if response.status_code in (401, 403):
        raise HTTPException(401, "LocalLoop login required", headers={"WWW-Authenticate": "Bearer"})
    if response.status_code != 200:
        raise HTTPException(503, "LocalLoop authentication unavailable")
    try:
        identity = Identity.model_validate(response.json())
    except (ValueError, ValidationError):
        raise HTTPException(503, "LocalLoop authentication unavailable") from None
    request.app.state.limits.check(identity.id)
    return identity


async def require_organizer(identity: Annotated[Identity, Depends(require_identity)]) -> Identity:
    if identity.role != "organizer":
        raise HTTPException(403, "Organizer access required")
    return identity
