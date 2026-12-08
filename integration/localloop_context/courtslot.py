from asyncio import timeout
from datetime import UTC, datetime, timedelta
from typing import Literal
from urllib.parse import quote

import httpx
from pydantic import AwareDatetime, BaseModel, Field, ValidationError, model_validator

from localloop_context.service import IntegrationCache, Settings, _cache_ttl, _get_with_one_retry


class Coordinates(BaseModel):
    lat: float = Field(ge=-90, le=90, allow_inf_nan=False)
    lon: float = Field(ge=-180, le=180, allow_inf_nan=False)


class Facility(BaseModel):
    id: str = Field(min_length=1, max_length=128)
    name: str
    type: str
    address: str
    location: Coordinates | None
    status: Literal["open", "closed"]
    detail_url: str | None
    updated_at: AwareDatetime


class Facilities(BaseModel):
    items: list[Facility]
    next_cursor: str | None


class AvailabilitySlot(BaseModel):
    unit_id: str
    start: AwareDatetime
    end: AwareDatetime
    status: Literal["available", "full", "closed"]
    remaining_capacity: int | None = Field(ge=0)

    @model_validator(mode="after")
    def valid_slot(self) -> "AvailabilitySlot":
        if self.end - self.start != timedelta(hours=1):
            raise ValueError("Expected a complete 60-minute slot")
        return self


class Availability(BaseModel):
    facility_id: str
    slots: list[AvailabilitySlot]
    updated_at: AwareDatetime


def _result(status: str, data: dict | None = None, *, cached: bool = False, reason: str | None = None) -> dict:
    body = {"status": status, "source": "courtslot", "cached": cached, "data": data}
    if reason:
        body["reason"] = reason
    return body


async def facility_context(
    client: httpx.AsyncClient, cache: IntegrationCache, settings: Settings,
    *, facility_id: str | None = None, filters: dict | None = None,
    start: datetime | None = None, end: datetime | None = None,
) -> tuple[int, dict]:
    params = dict(filters or {})
    path = "/api/public/facilities"
    model = Facilities
    ttl_cap = 300
    if facility_id is not None:
        path += "/" + quote(facility_id, safe="")
        model = Facility
    if start is not None and end is not None:
        if facility_id is None or not timedelta(0) < end - start <= timedelta(days=31):
            return 400, {"code": "INVALID_REQUEST", "message": "Use a positive range of up to 31 days"}
        path += "/availability"
        model = Availability
        params = {"start": start.astimezone(UTC).isoformat(), "end": end.astimezone(UTC).isoformat()}
        ttl_cap = 60
    if not settings.courtslot_api_key:
        return 200, _result("unavailable", reason="courtslot_key_not_configured")
    key = ("courtslot", path, tuple(sorted(params.items())))
    cached = cache.get(key)
    if cached is not None:
        return 200, _result("available", cached, cached=True)
    try:
        async with timeout(settings.timeout_seconds):
            response = await _get_with_one_retry(
                client, f"{settings.courtslot_base_url}{path}", params=params,
                headers={"X-API-Key": settings.courtslot_api_key},
                reserve=lambda: cache.reserve_attempt("courtslot"),
            )
    except (TimeoutError, httpx.RequestError):
        return 200, _result("unavailable", reason="courtslot_unavailable")
    if response.status_code == 404 and facility_id is not None:
        return 404, {"code": "FACILITY_NOT_FOUND", "message": "Facility not found"}
    if response.status_code == 400:
        return 400, {"code": "INVALID_REQUEST", "message": "CourtSlot rejected the facility query"}
    if response.status_code == 429:
        body = _result("unavailable", reason="courtslot_rate_limited")
        retry = response.headers.get("Retry-After", "")
        if retry.isascii() and retry.isdigit() and len(retry) <= 9:
            body["retry_after_seconds"] = int(retry)
        return 200, body
    if response.status_code in (401, 403):
        return 200, _result("unavailable", reason="courtslot_auth_failed")
    if response.status_code != 200:
        return 200, _result("unavailable", reason="courtslot_unavailable")
    try:
        parsed = model.model_validate(response.json())
        if isinstance(parsed, Facility) and parsed.id != facility_id:
            raise ValueError("Facility mismatch")
        if isinstance(parsed, Availability):
            if parsed.facility_id != facility_id or any(
                slot.start < start or slot.end > end for slot in parsed.slots
            ):
                raise ValueError("Availability does not match query")
        data = parsed.model_dump(mode="json")
    except (ValueError, ValidationError):
        return 200, _result("unavailable", reason="invalid_courtslot_response")
    ttl = _cache_ttl(response, min(settings.cache_seconds, ttl_cap))
    if ttl > 0:
        cache.put(key, data, ttl)
    return 200, _result("available", data)
