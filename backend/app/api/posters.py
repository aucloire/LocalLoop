"""Owner-scoped event poster uploads and public delivery of published posters."""
from datetime import UTC, datetime
from io import BytesIO
from os import getenv
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from PIL import Image, ImageOps, UnidentifiedImageError
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, sessionmaker
from typing import Annotated

from app.api.auth import require_organizer_account
from app.api.events import get_sessions
from app.api.participation import error_response
from app.domain.models import Event, EventStatus
from app.infrastructure.auth import Principal

router = APIRouter(tags=["Event posters"])
MAX_UPLOAD_BYTES = 3 * 1024 * 1024


def poster_directory(sessions: sessionmaker[Session]) -> Path:
    bind = sessions.kw["bind"]
    database_path = Path(bind.url.database)
    return Path(getenv("LOCALLOOP_MEDIA_DIR", str(database_path.parent / "event-posters")))


def may_change(event: Event, organizer_id: str) -> JSONResponse | None:
    if event.organizer_id != organizer_id:
        return error_response(403, "FORBIDDEN", "Only the event organizer may change this poster")
    if event.status == EventStatus.CANCELLED.value:
        return error_response(409, "EVENT_NOT_EDITABLE", "Cancelled events cannot be edited")
    if event.status == EventStatus.PUBLISHED.value and (
        event.starts_at is None or event.starts_at <= datetime.now(UTC).replace(tzinfo=None)
    ):
        return error_response(409, "EVENT_NOT_EDITABLE", "Events cannot be edited after they start")
    return None


def poster_response(sessions: sessionmaker[Session], event: Event, *, public: bool) -> FileResponse | JSONResponse:
    if not event.poster_file:
        return error_response(404, "POSTER_NOT_FOUND", "Poster not found")
    filename = event.poster_file
    if not filename.endswith('.webp') or len(filename) != 37 or not all(
        c in '0123456789abcdef' for c in filename[:32]
    ):
        return error_response(404, "POSTER_NOT_FOUND", "Poster not found")
    image = poster_directory(sessions) / filename
    if not image.is_file():
        return error_response(404, "POSTER_NOT_FOUND", "Poster not found")
    return FileResponse(image, media_type="image/webp", headers={
        "Cache-Control": "public, max-age=3600" if public else "no-store",
        "X-Content-Type-Options": "nosniff",
    })


@router.get("/api/events/{event_id}/poster")
def public_poster(event_id: int, sessions: Annotated[sessionmaker[Session], Depends(get_sessions)]):
    with sessions() as session:
        event = session.get(Event, event_id)
        if event is None or event.status != EventStatus.PUBLISHED.value:
            return error_response(404, "POSTER_NOT_FOUND", "Poster not found")
        return poster_response(sessions, event, public=True)


@router.get("/api/organizer/events/{event_id}/poster")
def organizer_poster(event_id: int, organizer: Annotated[Principal, Depends(require_organizer_account)],
                     sessions: Annotated[sessionmaker[Session], Depends(get_sessions)]):
    with sessions() as session:
        event = session.get(Event, event_id)
        if event is None:
            return error_response(404, "EVENT_NOT_FOUND", "Event not found")
        if event.organizer_id != organizer.user_id:
            return error_response(403, "FORBIDDEN", "Not your event")
        return poster_response(sessions, event, public=False)


class PosterFramingRequest(BaseModel):
    focus_x: float = Field(ge=0, le=1, allow_inf_nan=False)
    focus_y: float = Field(ge=0, le=1, allow_inf_nan=False)
    zoom: float = Field(ge=1, le=2, allow_inf_nan=False)


@router.patch("/api/organizer/events/{event_id}/poster/framing")
def change_poster_framing(event_id: int, body: PosterFramingRequest,
                          organizer: Annotated[Principal, Depends(require_organizer_account)],
                          sessions: Annotated[sessionmaker[Session], Depends(get_sessions)]):
    with sessions.begin() as session:
        session.connection().exec_driver_sql("BEGIN IMMEDIATE")
        event = session.get(Event, event_id)
        if event is None:
            return error_response(404, "EVENT_NOT_FOUND", "Event not found")
        forbidden = may_change(event, organizer.user_id)
        if forbidden is not None:
            return forbidden
        if not event.poster_file:
            return error_response(409, "POSTER_NOT_SET", "Upload a poster first")
        event.poster_focus_x = body.focus_x
        event.poster_focus_y = body.focus_y
        event.poster_zoom = body.zoom
    return {"changed": True}


@router.put("/api/organizer/events/{event_id}/poster")
async def upload_poster(event_id: int,
                        organizer: Annotated[Principal, Depends(require_organizer_account)],
                        sessions: Annotated[sessionmaker[Session], Depends(get_sessions)],
                        file: UploadFile = File(...)):
    with sessions() as session:
        event = session.get(Event, event_id)
        if event is None:
            return error_response(404, "EVENT_NOT_FOUND", "Event not found")
        forbidden = may_change(event, organizer.user_id)
        if forbidden is not None:
            return forbidden
    if file.content_type not in ("image/jpeg", "image/png", "image/webp"):
        return error_response(415, "POSTER_FORMAT", "Choose a JPEG, PNG or WebP image")
    raw = await file.read(MAX_UPLOAD_BYTES + 1)
    await file.close()
    if len(raw) > MAX_UPLOAD_BYTES:
        return error_response(413, "POSTER_TOO_LARGE", "Choose an image smaller than 3 MB")
    try:
        with Image.open(BytesIO(raw)) as inspection:
            if inspection.format not in ("JPEG", "PNG", "WEBP") or inspection.width * inspection.height > 16_000_000:
                return error_response(422, "POSTER_INVALID", "Poster format or dimensions are not supported")
            inspection.verify()
        with Image.open(BytesIO(raw)) as source:
            image = ImageOps.exif_transpose(source)
            image.thumbnail((1600, 1600))
            image = image.convert("RGBA" if "A" in image.getbands() else "RGB")
            target = poster_directory(sessions)
            target.mkdir(mode=0o750, parents=True, exist_ok=True)
            filename = uuid4().hex + ".webp"
            destination = target / filename
            image.save(destination, format="WEBP", quality=84)
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError):
        return error_response(422, "POSTER_INVALID", "The selected image is invalid")
    old_file = None
    try:
        with sessions.begin() as session:
            session.connection().exec_driver_sql("BEGIN IMMEDIATE")
            event = session.get(Event, event_id)
            if event is None:
                destination.unlink(missing_ok=True)
                return error_response(404, "EVENT_NOT_FOUND", "Event not found")
            forbidden = may_change(event, organizer.user_id)
            if forbidden is not None:
                destination.unlink(missing_ok=True)
                return forbidden
            old_file = event.poster_file
            event.poster_file = filename
    except Exception:
        destination.unlink(missing_ok=True)
        raise
    if old_file:
        (poster_directory(sessions) / old_file).unlink(missing_ok=True)
    return {"poster_file": filename}


@router.delete("/api/organizer/events/{event_id}/poster")
def remove_poster(event_id: int,
                  organizer: Annotated[Principal, Depends(require_organizer_account)],
                  sessions: Annotated[sessionmaker[Session], Depends(get_sessions)]):
    old_file = None
    with sessions.begin() as session:
        session.connection().exec_driver_sql("BEGIN IMMEDIATE")
        event = session.get(Event, event_id)
        if event is None:
            return error_response(404, "EVENT_NOT_FOUND", "Event not found")
        forbidden = may_change(event, organizer.user_id)
        if forbidden is not None:
            return forbidden
        old_file = event.poster_file
        event.poster_file = None
        event.poster_focus_x = 0.5
        event.poster_focus_y = 0.5
        event.poster_zoom = 1.0
    if old_file:
        (poster_directory(sessions) / old_file).unlink(missing_ok=True)
    return {"changed": bool(old_file)}
