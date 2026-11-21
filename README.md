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

The FastAPI backend currently exposes `GET /api/health` and includes an automated test.
From the repository root, run the test with `python -m pytest backend/tests` after installing the backend's development dependencies in a virtual environment.

## API contract

The draft HTTP API contract is in [`docs/api/openapi.yaml`](docs/api/openapi.yaml).
Only `GET /api/health` is implemented; other operations are planned.

## Status

Backend foundation is available. Frontend and deployment infrastructure are not yet implemented.
