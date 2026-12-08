"""WGS84 location metadata, API privacy and SQLite upgrades."""
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import inspect

from app.application.events import create_event_draft, update_event_draft
from app.infrastructure.database import create_sqlite_engine, create_session_factory
from app.infrastructure.migrations import CURRENT_SCHEMA_VERSION, migrate_database, check_database_ready
from app.domain.models import Event
from app.main import app

PASSWORD = "safe-demo-passphrase-2026"


@pytest.fixture
def api(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("LOCALLOOP_DATABASE_PATH", str(tmp_path / "coordinates.sqlite3"))
    monkeypatch.setenv("LOCALLOOP_JWT_SECRET", "valid-jwt-signing-secret-longer-than-thirty-two")
    with TestClient(app) as client:
        yield client


def organizer_auth(client: TestClient) -> dict[str, str]:
    signup = client.post("/api/auth/register", json={
        "email": "event-owner@example.com", "password": PASSWORD, "role": "organizer",
    })
    assert signup.status_code == 201, signup.text
    login = client.post("/api/auth/login", json={"email": "event-owner@example.com", "password": PASSWORD})
    assert login.status_code == 200, login.text
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def ready_event():
    start = datetime.now(UTC) + timedelta(days=10)
    return {"title": "Outdoor tennis", "capacity": 10, "location": "Bandung",
        "event_format": "in_person", "starts_at": start.isoformat(),
        "ends_at": (start + timedelta(hours=3)).isoformat(),
        "latitude": -6.9175, "longitude": 107.6191, "venue_type": "outdoor"}


def test_coordinates_and_venue_type_are_published_only(api):
    owner = organizer_auth(api)
    created = api.post("/api/events", headers=owner, json=ready_event())
    assert created.status_code == 201, created.text
    event_id = created.json()["id"]
    assert api.get(f"/api/events/{event_id}").status_code == 404
    private = api.get(f"/api/organizer/events/{event_id}", headers=owner).json()
    assert (private["latitude"], private["longitude"], private["venue_type"]) == (-6.9175, 107.6191, "outdoor")
    assert api.post(f"/api/events/{event_id}/publish", headers=owner).status_code == 200
    published = api.get(f"/api/events/{event_id}").json()
    assert published["latitude"] == -6.9175
    assert published["longitude"] == 107.6191
    assert published["venue_type"] == "outdoor"
    assert api.get("/api/events").json()["items"][0] == published
    assert "email" not in str(published)
    assert "organizer_id" not in str(published)


@pytest.mark.parametrize("updates", [
    {"latitude": -6.9175}, {"longitude": 107.6191},
    {"latitude": 91, "longitude": 1}, {"latitude": 0, "longitude": 181},
    {"latitude": "NaN", "longitude": 1}, {"venue_type": "spaceport"},
])
def test_rejects_invalid_coordinate_fields(api, updates):
    owner = organizer_auth(api)
    created = api.post("/api/events", headers=owner, json={"title": "Test", "capacity": 2})
    event_id = created.json()["id"]
    assert api.patch(f"/api/events/{event_id}", headers=owner, json=updates).status_code in (409, 422)


def test_partial_updates_keep_or_clear_coordinate_pairs_atomically(api):
    owner = organizer_auth(api)
    event_id = api.post("/api/events", headers=owner, json=ready_event()).json()["id"]
    assert api.patch(f"/api/events/{event_id}", headers=owner, json={"latitude": -7.0}).status_code == 200
    assert api.get(f"/api/organizer/events/{event_id}", headers=owner).json()["longitude"] == 107.6191
    assert api.patch(f"/api/events/{event_id}", headers=owner, json={"latitude": None}).status_code in (409, 422)
    assert api.patch(f"/api/events/{event_id}", headers=owner, json={"latitude": None, "longitude": None}).status_code == 200
    detail = api.get(f"/api/organizer/events/{event_id}", headers=owner).json()
    assert detail["latitude"] is None and detail["longitude"] is None


def test_schema_v6_to_v7_preserves_existing_event_records(tmp_path: Path):
    engine = create_sqlite_engine(tmp_path / "upgrade.sqlite3")
    try:
        assert migrate_database(engine) is True
        # Re-create the exact v6 event columns without dropping a column that a
        # v7 CHECK constraint references. All other tables are unchanged.
        with engine.connect() as conn:
            conn.exec_driver_sql("PRAGMA foreign_keys=OFF")
            conn.exec_driver_sql("BEGIN IMMEDIATE")
            conn.exec_driver_sql("DROP TABLE events")
            conn.exec_driver_sql("""CREATE TABLE events (
                id INTEGER PRIMARY KEY, title VARCHAR(200) NOT NULL,
                category VARCHAR(64), description VARCHAR(2000),
                registration_opens_at DATETIME, registration_closes_at DATETIME,
                cancellation_reason VARCHAR(500), organizer_id VARCHAR(64),
                capacity INTEGER NOT NULL, event_format VARCHAR(16),
                starts_at DATETIME, ends_at DATETIME, location VARCHAR(240),
                waitlist_enabled BOOLEAN NOT NULL, status VARCHAR(16) NOT NULL,
                CONSTRAINT ck_events_positive_capacity CHECK (capacity > 0),
                CONSTRAINT ck_events_status CHECK (status IN ('draft','published','cancelled')),
                CONSTRAINT ck_events_format CHECK (event_format IS NULL OR event_format IN ('in_person','online'))
            )""")
            conn.exec_driver_sql("INSERT INTO events (id,title,capacity,status,waitlist_enabled) VALUES (71,'Historical event',6,'published',0)")
            conn.exec_driver_sql("DELETE FROM schema_migrations WHERE version >= 7")
            conn.commit()
        assert migrate_database(engine) is True
        check_database_ready(engine)
        with engine.connect() as conn:
            assert conn.exec_driver_sql("SELECT title,capacity,latitude,longitude,venue_type FROM events WHERE id=71").one() == (
                "Historical event", 6, None, None, None)
            assert conn.exec_driver_sql("SELECT MAX(version) FROM schema_migrations").scalar_one() == CURRENT_SCHEMA_VERSION == 10
        assert migrate_database(engine) is False
    finally:
        engine.dispose()


def test_service_layer_rejects_unpaired_coordinates(tmp_path: Path):
    engine = create_sqlite_engine(tmp_path / "direct.sqlite3")
    try:
        migrate_database(engine)
        sessions = create_session_factory(engine)
        with pytest.raises(ValueError, match="both"):
            create_event_draft(sessions, organizer_id="owner", title="Test", capacity=1, latitude=0.0)
        event_id = create_event_draft(sessions, organizer_id="owner", title="Test", capacity=1,
            latitude=0.0, longitude=0.0)
        with pytest.raises(ValueError, match="both"):
            update_event_draft(sessions, event_id, "owner", longitude=None)
        with sessions() as session:
            event = session.get(Event, event_id)
            assert event.latitude == 0 and event.longitude == 0
    finally:
        engine.dispose()


def test_facility_association_and_published_venue_changes(api):
    owner = organizer_auth(api)
    event = ready_event() | {"courtslot_facility_id": "fac-bandung-lapangan"}
    created = api.post("/api/events", headers=owner, json=event)
    assert created.status_code == 201, created.text
    event_id = created.json()["id"]
    detail = f"/api/organizer/events/{event_id}"
    assert api.get(detail, headers=owner).json()["courtslot_facility_id"] == "fac-bandung-lapangan"
    assert api.post(f"/api/events/{event_id}/publish", headers=owner).status_code == 200
    public = f"/api/events/{event_id}"
    assert api.get(public).json()["courtslot_facility_id"] == "fac-bandung-lapangan"
    response = api.patch(f"{public}/published", headers=owner, json={"location": "Another venue"})
    assert response.status_code == 200, response.text
    updated = api.get(detail, headers=owner).json()
    assert all(updated[name] is None for name in ("latitude", "longitude", "venue_type", "courtslot_facility_id"))
    response = api.patch(f"{public}/published", headers=owner, json={
        "location": "New court", "courtslot_facility_id": "fac-new", "latitude": 0, "longitude": 0,
        "venue_type": "outdoor",
    })
    assert response.status_code == 200, response.text
    assert api.get(public).json()["courtslot_facility_id"] == "fac-new"
    assert api.patch(f"{public}/published", headers=owner, json={"latitude": None}).status_code == 409


def test_draft_facility_association_clears_on_manual_venue_change(api):
    owner = organizer_auth(api)
    event_id = api.post("/api/events", headers=owner, json=ready_event() | {
        "courtslot_facility_id": "fac-bandung-lapangan",
    }).json()["id"]
    assert api.patch(f"/api/events/{event_id}", headers=owner, json={"latitude": -7.0}).status_code == 200
    detail = api.get(f"/api/organizer/events/{event_id}", headers=owner).json()
    assert detail["courtslot_facility_id"] is None
    assert detail["longitude"] == 107.6191
    assert api.patch(f"/api/events/{event_id}", headers=owner, json={
        "event_format": "online", "courtslot_facility_id": "fac-invalid",
    }).status_code == 409


def test_schema_v9_to_v10_preserves_event_and_participation(tmp_path):
    engine = create_sqlite_engine(tmp_path / "venue-upgrade.sqlite3")
    try:
        migrate_database(engine)
        with engine.begin() as conn:
            conn.exec_driver_sql("ALTER TABLE events DROP COLUMN courtslot_facility_id")
            conn.exec_driver_sql("DELETE FROM schema_migrations WHERE version=10")
            conn.exec_driver_sql("INSERT INTO events (id,title,capacity,status,waitlist_enabled) VALUES (71,'Existing event',6,'published',0)")
            conn.exec_driver_sql("INSERT INTO registrations (id,event_id,participant_id,status) VALUES (81,71,'participant-legacy','confirmed')")
        assert migrate_database(engine) is True
        check_database_ready(engine)
        with engine.connect() as conn:
            assert conn.exec_driver_sql("SELECT title, courtslot_facility_id FROM events WHERE id=71").one() == ("Existing event", None)
            assert conn.exec_driver_sql("SELECT event_id,status FROM registrations WHERE id=81").one() == (71, "confirmed")
        assert migrate_database(engine) is False
    finally:
        engine.dispose()
