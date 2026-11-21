# LocalLoop

LocalLoop is an event discovery and participation management platform for local communities. Participants discover and register for events; organizers manage capacity, attendance, and audience insights.

## Project components

- `backend/` — FastAPI modular monolith for the participation lifecycle.
- `frontend/` — React Native (Expo) mobile application.
- `infra/` — Docker Compose, Nginx, and Cloudflare Tunnel configuration.
- `docs/` — Architecture notes and API documentation.

These directories will be created incrementally.

## Core capabilities

- Event registration, cancellation, and capacity enforcement.
- Waitlist management and seat recovery.
- Attendance reconfirmation and event check-in.
- Participation reporting and aggregated audience insights.

## Planned stack

- Backend: Python, FastAPI, Pydantic, SQLAlchemy, SQLite, Pytest.
- Frontend: React Native and Expo.
- Infrastructure: Docker Compose, Nginx, Cloudflare Tunnel, GitHub Actions.

## Deployment

Only the core API and supporting infrastructure will run on the team's Armbian STB. Mobile builds and external integration services will run elsewhere. LocalLoop will be deployed separately from existing STB applications.

## Backend development

The FastAPI backend exposes `GET /api/health`, `GET /api/events`, and `GET /api/events/{event_id}`.
After installing the backend's development dependencies in a virtual environment, run tests from the repository root with `python -m pytest backend/tests`.

For local API development, run `python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8765 --reload --reload-dir backend`.
The SQLite database defaults to `backend/data/localloop.sqlite3`. Set `LOCALLOOP_DATABASE_PATH` to override its location.
Startup creates missing tables but does not migrate existing tables. Databases created before the event-planning fields were added require a schema migration or an intentional reset of disposable local test data.
The catalog is empty until event data is added.

Event draft creation and publication are available as application services. Their HTTP write routes remain planned until verified organizer authentication is implemented.

## API contract

The draft HTTP API contract is in [`docs/api/openapi.yaml`](docs/api/openapi.yaml).
The health and event discovery GET operations are implemented; other operations are planned.

## Status

Backend foundation is available. Frontend and deployment infrastructure are not yet implemented.
