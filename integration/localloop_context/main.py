"""Read-only environmental context endpoint; run outside shared STB."""
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated, Literal

import httpx
from fastapi import FastAPI, Path, Request
from fastapi.responses import JSONResponse

from localloop_context.service import IntegrationCache, Settings, contextual_advisory


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    app.state.settings = Settings.from_env()
    app.state.cache = IntegrationCache()
    async with httpx.AsyncClient(timeout=httpx.Timeout(10.0), follow_redirects=False) as client:
        app.state.upstream = client
        yield


app = FastAPI(title="LocalLoop Context Integration", lifespan=lifespan)


@app.get("/api/context/health", tags=["health"])
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/context/events/{event_id}/{kind}", tags=["Environment"],
         operation_id="get_event_environmental_context")
async def environment_for_event(
    request: Request,
    event_id: Annotated[int, Path(ge=1)],
    kind: Literal["assessment", "recommendations"],
) -> JSONResponse:
    code, body = await contextual_advisory(
        request.app.state.upstream,
        request.app.state.cache,
        request.app.state.settings,
        event_id,
        kind,
    )
    return JSONResponse(status_code=code, content=body, headers={"Cache-Control": "no-store"})
