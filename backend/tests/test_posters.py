from datetime import UTC, datetime, timedelta
from io import BytesIO
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import inspect

from app.application.accounts import authenticate_account, provision_organizer
from app.domain.models import Event
from app.infrastructure.auth import issue_access_token
from app.main import app


def test_poster_upload_preview_publish_and_remove(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("LOCALLOOP_DATABASE_PATH", str(tmp_path / "event.sqlite3"))
    monkeypatch.setenv("LOCALLOOP_MEDIA_DIR", str(tmp_path / "posters"))
    monkeypatch.setenv("LOCALLOOP_JWT_SECRET", "local-loop-test-secret-of-sufficient-length")
    with TestClient(app) as client:
        sessions = app.state.sessions
        provision_organizer(sessions, "poster@example.com", "secure-password-for-organizer")
        token = issue_access_token(authenticate_account(sessions, "poster@example.com", "secure-password-for-organizer"))
        auth = {"Authorization": f"Bearer {token}"}
        start = datetime.now(UTC) + timedelta(days=10)
        event = client.post('/api/events', headers=auth, json={
            "title": "Community concert", "capacity": 20, "event_format": "in_person",
            "starts_at": start.isoformat(), "ends_at": (start + timedelta(hours=1)).isoformat(),
            "location": "Town hall",
        })
        assert event.status_code == 201, event.text
        event_id = event.json()['id']
        image = Image.new('RGB', (400, 300), color='yellow')
        buffer = BytesIO()
        image.save(buffer, format='PNG')
        data = buffer.getvalue()
        response = client.put(f'/api/organizer/events/{event_id}/poster', headers=auth,
                              files={'file': ('poster.png', data, 'image/png')})
        assert response.status_code == 200, response.text
        assert response.json()['poster_file'].endswith('.webp')
        assert client.get(f'/api/events/{event_id}/poster').status_code == 404
        assert client.get(f'/api/organizer/events/{event_id}/poster', headers=auth).status_code == 200
        assert client.patch(f'/api/organizer/events/{event_id}/poster/framing', headers=auth,
                            json={'focus_x': 0.7, 'focus_y': 0.2, 'zoom': 1.4}).status_code == 200
        assert client.post(f'/api/events/{event_id}/publish', headers=auth).status_code == 200
        catalog = client.get('/api/events').json()['items'][0]
        assert catalog['poster_focus_x'] == 0.7
        assert catalog['poster_file'] is not None
        assert client.get(f'/api/events/{event_id}/poster').headers['content-type'] == 'image/webp'
        assert client.delete(f'/api/organizer/events/{event_id}/poster', headers=auth).status_code == 200
        assert client.get(f'/api/events/{event_id}/poster').status_code == 404


def test_invalid_upload_rejected(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("LOCALLOOP_DATABASE_PATH", str(tmp_path / "event.sqlite3"))
    monkeypatch.setenv("LOCALLOOP_JWT_SECRET", "local-loop-test-secret-of-sufficient-length")
    with TestClient(app) as client:
        provision_organizer(app.state.sessions, 'badposter@example.com', 'secure-password-for-organizer')
        auth = {'Authorization': 'Bearer ' + issue_access_token(
            authenticate_account(app.state.sessions, 'badposter@example.com', 'secure-password-for-organizer'))}
        response = client.post('/api/events', headers=auth, json={'title':'Test event', 'capacity':10})
        event_id = response.json()['id']
        assert client.put(f'/api/organizer/events/{event_id}/poster', headers=auth,
            files={'file':('bad.png', b'not-image', 'image/png')}).status_code == 422
        assert client.get(f'/api/organizer/events/{event_id}', headers=auth).json()['poster_file'] is None
