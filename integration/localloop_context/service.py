"""HTTP adapters for LocalLoop public events and the agreed AERIVA contract.

This service is run *outside* the shared STB. No keys are sent to browsers or
Expo; the mobile client calls only this integration service's read-only API.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from asyncio import timeout as overall_timeout
from email.utils import parsedate_to_datetime
import re
from os import getenv
from time import monotonic
from urllib.parse import urlparse

import httpx
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, ValidationError, model_validator
from typing import Literal


@dataclass(frozen=True)
class Settings:
    localloop_base_url: str
    aeriva_base_url: str
    aeriva_api_key: str | None
    cache_seconds: int = 300
    timeout_seconds: float = 10.0

    @classmethod
    def from_env(cls) -> Settings:
        return cls(
            localloop_base_url=_safe_base_url(getenv("LOCALLOOP_API_BASE_URL", "https://localloop.stei.fun")),
            aeriva_base_url=_safe_base_url(getenv("AERIVA_BASE_URL", "https://aeriva.stei.site")),
            aeriva_api_key=getenv("LOCALLOOP_AERIVA_API_KEY") or None,
        )


def _safe_base_url(raw: str) -> str:
    """Permit HTTPS endpoints; local HTTP only on loopback for development."""
    parsed = urlparse(raw)
    if parsed.scheme == "https" or (parsed.scheme == "http" and parsed.hostname in ("127.0.0.1", "localhost", "::1")):
        if parsed.hostname and not parsed.username and not parsed.password and not parsed.query and not parsed.fragment and parsed.path in ("", "/"):
            return raw.rstrip("/")
    raise ValueError("Integration URLs must be HTTPS base URLs (HTTP is allowed on loopback only)")


class EventContext(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: int = Field(ge=1)
    status: str
    event_format: str | None = None
    venue_type: str | None = None
    latitude: float | None = Field(default=None, ge=-90, le=90, allow_inf_nan=False)
    longitude: float | None = Field(default=None, ge=-180, le=180, allow_inf_nan=False)
    starts_at: AwareDatetime | None = None
    ends_at: AwareDatetime | None = None


class Indicator(BaseModel):
    type: str
    value: float | None = Field(default=None, allow_inf_nan=False)
    unit: str
    status: Literal["available", "unavailable"]
    source: str | None = None
    updated_at: AwareDatetime | None = None

    @model_validator(mode="after")
    def unavailable_indicator_has_no_value(self) -> "Indicator":
        if self.status == "unavailable" and self.value is not None:
            raise ValueError("Unavailable indicators must have a null value")
        return self


class AssessmentPeriod(BaseModel):
    start: AwareDatetime
    end: AwareDatetime
    caution_level: Literal["good", "moderate", "caution", "high_caution"] | None
    assessment_status: Literal["available", "insufficient_data"]
    indicators: list[Indicator]

    @model_validator(mode="after")
    def status_is_consistent(self) -> "AssessmentPeriod":
        if (self.assessment_status == "available") != (self.caution_level is not None):
            raise ValueError("A caution level requires an available assessment")
        if self.start >= self.end:
            raise ValueError("Assessment period must have a positive duration")
        return self


class Assessment(BaseModel):
    location: dict[str, float]
    timezone: str
    generated_at: AwareDatetime
    data_status: Literal["available", "partial", "unavailable"]
    periods: list[AssessmentPeriod]


class RecommendedPeriod(BaseModel):
    start: AwareDatetime
    end: AwareDatetime
    caution_level: Literal["good", "moderate", "caution", "high_caution"]


class Recommendations(BaseModel):
    location: dict[str, float]
    window: dict[str, AwareDatetime]
    generated_at: AwareDatetime
    status: Literal["available", "insufficient_data"]
    recommended_period: RecommendedPeriod | None
    reasons: list[str]
    message: str | None = None

    @model_validator(mode="after")
    def recommendation_matches_status(self) -> "Recommendations":
        if (self.status == "available") != (self.recommended_period is not None):
            raise ValueError("A recommended period requires available data")
        return self


class IntegrationCache:
    """Small in-process cache of validated external results, not user data."""
    def __init__(self) -> None:
        self._entries: dict[tuple, tuple[float, dict]] = {}

    def get(self, key: tuple) -> dict | None:
        value = self._entries.get(key)
        if value is None:
            return None
        expiry, data = value
        if monotonic() < expiry:
            return data.copy()
        del self._entries[key]
        return None

    def put(self, key: tuple, value: dict, seconds: int) -> None:
        if len(self._entries) >= 1024:
            self._entries.clear()  # Bound memory use on modest integration hosts.
        self._entries[key] = (monotonic() + seconds, value.copy())


async def _get_with_one_retry(client: httpx.AsyncClient, url: str, **kwargs) -> httpx.Response:
    """Retry only idempotent GET network faults and 502/503/504, once at most."""
    for attempt in range(2):
        try:
            response = await client.get(url, **kwargs)
        except httpx.RequestError:
            if attempt == 0:
                continue
            raise
        if response.status_code in (502, 503, 504) and attempt == 0:
            continue
        return response
    raise RuntimeError("Unreachable retry state")


def _cache_ttl(response: httpx.Response, default_seconds: int) -> int:
    """Honor provider HTTP expiration; never exceed the 300-second contract cap."""
    age_limit = max(0, min(default_seconds, 300))
    control = response.headers.get("cache-control", "").lower()
    if "no-store" in control or "no-cache" in control or "private" in control:
        return 0
    max_age = re.search(r"(?:^|,)\s*max-age\s*=\s*(\d+)\b", control)
    if max_age:
        age = response.headers.get("age", "0")
        age_seconds = int(age) if age.isdigit() else 0
        age_limit = min(age_limit, max(0, int(max_age.group(1)) - age_seconds))
    if response.headers.get("expires"):
        try:
            expiry = parsedate_to_datetime(response.headers["expires"])
            if expiry.tzinfo is None:
                return 0
            seconds_remaining = int((expiry - datetime.now(UTC)).total_seconds())
            age_limit = min(age_limit, max(0, seconds_remaining))
        except (TypeError, ValueError, OverflowError):
            return 0
    return age_limit


async def contextual_advisory(
    client: httpx.AsyncClient,
    cache: IntegrationCache,
    settings: Settings,
    event_id: int,
    kind: str,
) -> tuple[int, dict]:
    """Return (HTTP status, advisory) under one bounded 10-second budget."""
    if kind not in ("assessment", "recommendations"):
        raise ValueError("Unsupported advisory kind")
    try:
        async with overall_timeout(settings.timeout_seconds):
            return await _advisory_within_budget(client, cache, settings, event_id, kind)
    except TimeoutError:
        return 200, _fallback(event_id, "upstream_timeout")


async def _advisory_within_budget(
    client: httpx.AsyncClient,
    cache: IntegrationCache,
    settings: Settings,
    event_id: int,
    kind: str,
) -> tuple[int, dict]:
    try:
        event_response = await _get_with_one_retry(client, f"{settings.localloop_base_url}/api/events/{event_id}")
    except httpx.RequestError:
        return 200, _fallback(event_id, "localloop_unavailable")
    if event_response.status_code == 404:
        return 404, {"code": "EVENT_NOT_FOUND", "message": "Published event not found"}
    if event_response.status_code != 200:
        return 200, _fallback(event_id, "localloop_unavailable")
    try:
        event = EventContext.model_validate(event_response.json())
    except (ValueError, ValidationError):
        return 200, _fallback(event_id, "invalid_event_context")
    if event.status != "published":
        return 404, {"code": "EVENT_NOT_FOUND", "message": "Published event not found"}
    if event.event_format == "online":
        return 200, _fallback(event_id, "online_event", "not_applicable")
    if event.venue_type == "indoor":
        return 200, _fallback(event_id, "indoor_venue", "not_applicable")
    if event.latitude is None or event.longitude is None:
        return 200, _fallback(event_id, "coordinates_missing", "not_applicable")
    if event.starts_at is None or event.ends_at is None or event.starts_at >= event.ends_at:
        return 200, _fallback(event_id, "schedule_missing", "not_applicable")
    if not settings.aeriva_api_key:
        return 200, _fallback(event_id, "aeriva_key_not_configured")

    params = {
        "lat": event.latitude,
        "lon": event.longitude,
        "start": event.starts_at.astimezone(UTC).isoformat(),
        "end": event.ends_at.astimezone(UTC).isoformat(),
    }
    key = (kind, event.latitude, event.longitude, params["start"], params["end"])
    cached = cache.get(key)
    if cached is not None:
        return 200, {"status": cached["status"], "event_id": event_id, "source": "aeriva", "cached": True, "data": cached["data"]}
    try:
        upstream = await _get_with_one_retry(
            client, f"{settings.aeriva_base_url}/api/v1/environment/{kind}",
            params=params, headers={"X-API-Key": settings.aeriva_api_key},
        )
    except httpx.RequestError:
        return 200, _fallback(event_id, "aeriva_unavailable")
    if upstream.status_code == 429:
        # Do not sleep or retry on 429: that might exceed the request budget.
        body = _fallback(event_id, "aeriva_rate_limited")
        retry = upstream.headers.get("Retry-After", "")
        if retry.isdigit():
            body["retry_after_seconds"] = int(retry)
        return 200, body
    if upstream.status_code == 422:
        return 200, _fallback(event_id, "forecast_out_of_range", "insufficient_data")
    if upstream.status_code in (401, 403):
        return 200, _fallback(event_id, "aeriva_auth_failed")
    if upstream.status_code != 200:
        return 200, _fallback(event_id, "aeriva_unavailable")
    try:
        parsed = (Assessment if kind == "assessment" else Recommendations).model_validate(upstream.json())
        data = parsed.model_dump(mode="json", exclude_none=False)
    except (ValueError, ValidationError):
        return 200, _fallback(event_id, "invalid_aeriva_response")

    if kind == "assessment":
        usable = parsed.data_status != "unavailable" and any(
            period.assessment_status == "available" for period in parsed.periods
        )
    else:
        usable = parsed.status == "available" and parsed.recommended_period is not None
    status = "available" if usable else "insufficient_data"
    ttl = _cache_ttl(upstream, settings.cache_seconds)
    if ttl > 0:
        cache.put(key, {"status": status, "data": data}, ttl)
    return 200, {"status": status, "event_id": event_id, "source": "aeriva", "cached": False, "data": data}


def _fallback(event_id: int, reason: str, status: str = "unavailable") -> dict:
    return {"status": status, "reason": reason, "event_id": event_id, "source": "aeriva", "cached": False, "data": None}
