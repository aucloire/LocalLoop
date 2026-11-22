from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from os import getenv
from pathlib import Path

from fastapi import FastAPI

from app.api.auth import (
    AuthError, auth_error_handler, rate_limit_error_handler, router as auth_router,
)

from app.api.events import router as events_router
from app.api.audience import router as audience_router
from app.api.organizer import router as organizer_router
from app.api.participation import router as participation_router
from app.api.profile import router as profile_router
from app.api.notifications import router as notifications_router
from app.api.posters import router as posters_router
from app.api.read_models import router as read_models_router
from app.api.partners import (
    PartnerApiError, partner_api_error_handler, router as partner_router,
)
from app.infrastructure.database import create_session_factory, create_sqlite_engine
from app.infrastructure.migrations import ensure_database_ready
from app.infrastructure.rate_limits import RateLimitExceeded


@asynccontextmanager
async def lifespan(api: FastAPI) -> AsyncIterator[None]:
    default_path = Path(__file__).resolve().parents[1] / "data" / "localloop.sqlite3"
    database_path = Path(getenv("LOCALLOOP_DATABASE_PATH", str(default_path)))
    engine = create_sqlite_engine(database_path)
    try:
        ensure_database_ready(engine)
        api.state.sessions = create_session_factory(engine)
        yield
    finally:
        engine.dispose()


app = FastAPI(title="LocalLoop API", lifespan=lifespan)
app.include_router(events_router)
app.include_router(audience_router)
app.include_router(organizer_router)
app.include_router(auth_router)
app.include_router(participation_router)
app.include_router(profile_router)
app.include_router(notifications_router)
app.include_router(posters_router)
app.include_router(read_models_router)
app.include_router(partner_router)
app.add_exception_handler(AuthError, auth_error_handler)
app.add_exception_handler(RateLimitExceeded, rate_limit_error_handler)
app.add_exception_handler(PartnerApiError, partner_api_error_handler)


@app.get("/api/health", tags=["health"])
def health() -> dict[str, str]:
    return {"status": "ok"}
