from asyncio import timeout
from typing import Literal

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from localloop_context.service import GeoPoint, IntegrationCache, Settings


class AddressSearch(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    query: str = Field(min_length=3, max_length=240)

    @field_validator("query")
    @classmethod
    def normalize_query(cls, value: str) -> str:
        value = " ".join(value.split())
        if len(value) < 3 or any(ord(char) < 32 for char in value):
            raise ValueError("Enter a venue name or address")
        return value


class DataSource(BaseModel):
    sourcename: str


class Rank(BaseModel):
    confidence: float = Field(ge=0, le=1, allow_inf_nan=False)


class Place(GeoPoint):
    formatted: str = Field(min_length=1, max_length=240)
    country_code: str
    result_type: Literal["amenity", "building", "street", "suburb", "district", "postcode",
                         "city", "county", "state", "country", "unknown"]
    rank: Rank
    datasource: DataSource


def _result(status: str, data: dict | None = None, *, reason: str | None = None) -> tuple[int, dict]:
    body = {"status": status, "source": "geoapify", "cached": False, "data": data}
    if reason:
        body["reason"] = reason
    return 200, body


async def geocode_address(client: httpx.AsyncClient, cache: IntegrationCache,
                          settings: Settings, query: str) -> tuple[int, dict]:
    if not settings.geoapify_api_key:
        return _result("unavailable", reason="geocoding_key_not_configured")
    if not cache.reserve_geocoding():
        return _result("unavailable", reason="geocoding_rate_limited")
    try:
        async with timeout(settings.timeout_seconds):
            response = await client.get(
                "https://api.geoapify.com/v1/geocode/search",
                params={"text": query, "format": "json", "filter": "countrycode:id",
                        "limit": 5, "apiKey": settings.geoapify_api_key},
            )
    except (TimeoutError, httpx.RequestError):
        return _result("unavailable", reason="geocoding_unavailable")
    if response.status_code == 429:
        return _result("unavailable", reason="geocoding_rate_limited")
    if response.status_code in (401, 403):
        return _result("unavailable", reason="geocoding_auth_failed")
    if response.status_code != 200:
        return _result("unavailable", reason="geocoding_unavailable")
    try:
        results = response.json()["results"]
        if not isinstance(results, list):
            raise ValueError("Expected location results")
    except (ValueError, KeyError, TypeError):
        return _result("unavailable", reason="invalid_geocoding_response")
    items = []
    valid_results = 0
    seen = set()
    for raw in results[:5]:
        try:
            place = Place.model_validate(raw)
        except ValidationError:
            continue
        valid_results += 1
        if (place.country_code.lower() != "id" or place.datasource.sourcename.lower() != "openstreetmap"
                or place.result_type not in ("amenity", "building", "street")):
            continue
        key = (place.formatted, place.lat, place.lon)
        if key in seen:
            continue
        seen.add(key)
        items.append({"label": place.formatted, "lat": place.lat, "lon": place.lon,
                      "result_type": place.result_type, "confidence": place.rank.confidence})
    if results and not valid_results:
        return _result("unavailable", reason="invalid_geocoding_response")
    return _result("available", {"items": items, "attribution": [
        {"label": "Powered by Geoapify", "url": "https://www.geoapify.com/"},
        {"label": "© OpenStreetMap contributors", "url": "https://www.openstreetmap.org/copyright"},
    ]})
