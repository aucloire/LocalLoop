from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.domain.models import Event
from app.main import app


@pytest.fixture
def catalog(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[TestClient, sessionmaker[Session]]]:
    monkeypatch.setenv("LOCALLOOP_DATABASE_PATH", str(tmp_path / "catalog.sqlite3"))
    with TestClient(app) as client:
        yield client, app.state.sessions


def add_event(
    sessions: sessionmaker[Session],
    title: str,
    status: str = "published",
    *,
    capacity: int = 2,
    waitlist_enabled: bool = False,
    organizer_id: str | None = "organizer-private",
) -> int:
    with sessions.begin() as session:
        event = Event(
            title=title,
            status=status,
            capacity=capacity,
            waitlist_enabled=waitlist_enabled,
            organizer_id=organizer_id,
        )
        session.add(event)
        session.flush()
        return event.id


def test_empty_catalog(catalog: tuple[TestClient, sessionmaker[Session]]) -> None:
    client, _ = catalog
    response = client.get("/api/events")

    assert response.status_code == 200
    assert response.json() == {"items": []}


def test_catalog_shows_only_published_events_in_id_order(
    catalog: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, sessions = catalog
    first_id = add_event(sessions, "Workshop", capacity=10, waitlist_enabled=True)
    add_event(sessions, "Draft", status="draft")
    last_id = add_event(sessions, "Festival", capacity=5)
    add_event(sessions, "Cancelled", status="cancelled")

    response = client.get("/api/events")

    assert response.status_code == 200
    assert response.json() == {"items": [
        {"id": first_id, "title": "Workshop", "capacity": 10, "waitlist_enabled": True, "status": "published"},
        {"id": last_id, "title": "Festival", "capacity": 5, "waitlist_enabled": False, "status": "published"},
    ]}
    assert "organizer_id" not in response.text


def test_published_event_detail_matches_contract(
    catalog: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, sessions = catalog
    event_id = add_event(sessions, "Community Workshop", capacity=12, waitlist_enabled=True)

    response = client.get(f"/api/events/{event_id}")

    assert response.status_code == 200
    assert response.json() == {
        "id": event_id,
        "title": "Community Workshop",
        "capacity": 12,
        "waitlist_enabled": True,
        "status": "published",
    }


@pytest.mark.parametrize("status", ["draft", "cancelled"])
def test_unpublished_event_is_hidden(
    catalog: tuple[TestClient, sessionmaker[Session]], status: str
) -> None:
    client, sessions = catalog
    event_id = add_event(sessions, "Hidden Event", status=status)

    response = client.get(f"/api/events/{event_id}")

    assert response.status_code == 404
    assert response.json() == {"code": "EVENT_NOT_FOUND", "message": "Event not found"}


def test_nonexistent_event_returns_contract_error(
    catalog: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, _ = catalog

    response = client.get("/api/events/999")

    assert response.status_code == 404
    assert response.json() == {"code": "EVENT_NOT_FOUND", "message": "Event not found"}


@pytest.mark.parametrize("path", ["/api/events/0", "/api/events/not-a-number"])
def test_invalid_event_id_is_rejected(
    catalog: tuple[TestClient, sessionmaker[Session]], path: str
) -> None:
    client, _ = catalog

    assert client.get(path).status_code == 422


def test_catalog_does_not_expose_partner_route_without_auth(
    catalog: tuple[TestClient, sessionmaker[Session]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, _ = catalog

    # Test both configurations independently of secrets loaded from .env.
    monkeypatch.delenv("LOCALLOOP_PARTNER_AERIVA_API_KEY", raising=False)
    monkeypatch.delenv("LOCALLOOP_PARTNER_COURTSLOT_API_KEY", raising=False)
    assert client.get("/api/public/events").status_code == 503
    monkeypatch.setenv(
        "LOCALLOOP_PARTNER_AERIVA_API_KEY", "test-key-for-aeriva-with-more-than-32-bytes",
    )
    assert client.get("/api/public/events").status_code == 401


def test_catalog_routes_appear_in_fastapi_openapi(
    catalog: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, _ = catalog
    spec = client.get("/openapi.json").json()

    assert spec["paths"]["/api/events"]["get"]["operationId"] == "list_events"
    assert spec["paths"]["/api/events/{event_id}"]["get"]["operationId"] == "get_event"
    assert "security" not in spec["paths"]["/api/events"]["get"]
