"""API-key protected read-only published-event catalog for other groups."""
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Path, Query, Request
from fastapi.responses import JSONResponse
from fastapi.security import APIKeyHeader
from pydantic import AwareDatetime
from sqlalchemy.orm import Session, sessionmaker

from app.api.events import (
    ApiError,
    EventListResponse,
    EventSummary,
    get_event,
    get_sessions,
    list_events,
)
from app.infrastructure.partner_keys import (
    InvalidPartnerKey,
    PartnerKeysUnavailable,
    authenticate_partner,
)

router = APIRouter(tags=["Partner Catalog"])
partner_key_header = APIKeyHeader(name="X-API-Key", auto_error=False, scheme_name="partnerApiKey")


class PartnerApiError(Exception):
    def __init__(self, status_code: int, code: str, message: str) -> None:
        self.status_code = status_code
        self.code = code
        self.message = message


async def partner_api_error_handler(_request: Request, exc: PartnerApiError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={"code": exc.code, "message": exc.message},
        headers={"Cache-Control": "no-store"},
    )


def require_partner_api_key(
    api_key: Annotated[str | None, Depends(partner_key_header)],
) -> str:
    try:
        return authenticate_partner(api_key)
    except PartnerKeysUnavailable as exc:
        raise PartnerApiError(503, "PARTNER_AUTH_UNAVAILABLE", "Partner access is not configured") from exc
    except InvalidPartnerKey as exc:
        raise PartnerApiError(401, "INVALID_API_KEY", "Valid X-API-Key header is required") from exc


@router.get(
    "/api/public/events",
    response_model=EventListResponse,
    response_model_exclude_none=True,
    response_model_exclude_defaults=True,
    operation_id="list_partner_events",
    responses={
        401: {"model": ApiError, "description": "Missing or invalid partner API key"},
        503: {"model": ApiError, "description": "Partner access is not configured"},
    },
)
def list_partner_events(
    _partner: Annotated[str, Depends(require_partner_api_key)],
    sessions: Annotated[sessionmaker[Session], Depends(get_sessions)],
    q: Annotated[str | None, Query(max_length=100)] = None,
    category: Annotated[str | None, Query(max_length=64)] = None,
    event_format: Literal["in_person", "online"] | None = None,
    location: Annotated[str | None, Query(max_length=100)] = None,
    starts_from: AwareDatetime | None = None,
    starts_before: AwareDatetime | None = None,
) -> EventListResponse:
    # Reuse exactly the public published-only query semantics and output model.
    return list_events(sessions, q, category, event_format, location, starts_from, starts_before)


@router.get(
    "/api/public/events/{event_id}",
    response_model=EventSummary,
    response_model_exclude_none=True,
    response_model_exclude_defaults=True,
    operation_id="get_partner_event",
    responses={
        401: {"model": ApiError, "description": "Missing or invalid partner API key"},
        404: {"model": ApiError, "description": "Event not published or does not exist"},
        503: {"model": ApiError, "description": "Partner access is not configured"},
    },
)
def get_partner_event(
    event_id: Annotated[int, Path(ge=1)],
    _partner: Annotated[str, Depends(require_partner_api_key)],
    sessions: Annotated[sessionmaker[Session], Depends(get_sessions)],
) -> EventSummary | JSONResponse:
    return get_event(event_id, sessions)
