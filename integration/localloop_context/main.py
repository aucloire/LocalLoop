from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import replace
from time import monotonic
from typing import Annotated, Literal

import httpx
from fastapi import Depends, FastAPI, HTTPException, Path, Query, Request
from fastapi.responses import JSONResponse
from pydantic import AwareDatetime

from localloop_context.access import RequestLimits, require_identity, require_organizer
from localloop_context.courtslot import facility_context
from localloop_context.geocoding import AddressSearch, geocode_address
from localloop_context.service import IntegrationCache, Settings, contextual_advisory, planning_advisory


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    app.state.settings = Settings.from_env()
    app.state.cache = IntegrationCache()
    app.state.limits = RequestLimits()
    async with httpx.AsyncClient(timeout=httpx.Timeout(10.0), follow_redirects=False, trust_env=False) as client:
        app.state.upstream = client
        yield


app = FastAPI(title="LocalLoop Context Integration", lifespan=lifespan)
EnvironmentKind = Literal["assessment", "recommendations", "planning-data"]
FacilityId = Annotated[str, Path(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9_-][A-Za-z0-9_.-]*$")]
Latitude = Annotated[float, Query(ge=-90, le=90, allow_inf_nan=False)]
Longitude = Annotated[float, Query(ge=-180, le=180, allow_inf_nan=False)]


@app.middleware("http")
async def no_store(request: Request, call_next):
    request.state.deadline = monotonic() + 10.0
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response


def services(request: Request):
    state = request.app.state
    remaining = max(0, request.state.deadline - monotonic())
    return state.upstream, state.cache, replace(
        state.settings, timeout_seconds=min(state.settings.timeout_seconds, remaining),
    )


def result(value: tuple[int, dict]) -> JSONResponse:
    code, body = value
    return JSONResponse(status_code=code, content=body)


@app.get("/api/context/health", tags=["health"])
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/context/events/{event_id}/{kind}", tags=["Environment"],
         operation_id="get_event_environmental_context", dependencies=[Depends(require_identity)])
async def environment_for_event(
    request: Request,
    event_id: Annotated[int, Path(ge=1)],
    kind: EnvironmentKind,
) -> JSONResponse:
    return result(await contextual_advisory(*services(request), event_id, kind))


@app.get("/api/context/planning/environment/{kind}", tags=["Environment"],
         dependencies=[Depends(require_organizer)])
async def environment_for_planning(
    request: Request, kind: EnvironmentKind, lat: Latitude, lon: Longitude,
    start: AwareDatetime, end: AwareDatetime,
) -> JSONResponse:
    return result(await planning_advisory(*services(request), kind, lat, lon, start, end))


@app.get("/api/context/facilities", tags=["Facilities"], dependencies=[Depends(require_identity)])
async def facilities(
    request: Request,
    city: Annotated[str | None, Query(max_length=100)] = None,
    type: Annotated[str | None, Query(max_length=64)] = None,
    lat: Annotated[float | None, Query(ge=-90, le=90, allow_inf_nan=False)] = None,
    lon: Annotated[float | None, Query(ge=-180, le=180, allow_inf_nan=False)] = None,
    radius_km: Annotated[float | None, Query(gt=0, allow_inf_nan=False)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    cursor: Annotated[str | None, Query(max_length=1024)] = None,
) -> JSONResponse:
    if (lat is None) != (lon is None) or (radius_km is not None and lat is None):
        raise HTTPException(400, "Coordinates must be paired; radius requires coordinates")
    filters = {k: v for k, v in dict(city=city, type=type, lat=lat, lon=lon,
                                    radius_km=radius_km, limit=limit, cursor=cursor).items() if v is not None}
    return result(await facility_context(*services(request), filters=filters))


@app.get("/api/context/facilities/{facility_id}", tags=["Facilities"], dependencies=[Depends(require_identity)])
async def facility(request: Request, facility_id: FacilityId) -> JSONResponse:
    return result(await facility_context(*services(request), facility_id=facility_id))


@app.get("/api/context/facilities/{facility_id}/availability", tags=["Facilities"],
         dependencies=[Depends(require_identity)])
async def availability(request: Request, facility_id: FacilityId,
                       start: AwareDatetime, end: AwareDatetime) -> JSONResponse:
    return result(await facility_context(*services(request), facility_id=facility_id, start=start, end=end))


@app.post("/api/context/planning/geocode", tags=["Location"],
          dependencies=[Depends(require_organizer)])
async def search_location(request: Request, body: AddressSearch) -> JSONResponse:
    return result(await geocode_address(*services(request), body.query))
