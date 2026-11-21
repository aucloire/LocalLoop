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

The FastAPI backend exposes `GET /api/health`, `GET /api/events`, `GET /api/events/{event_id}`, and the authenticated `GET /api/auth/me`.
After installing the backend's development dependencies in a virtual environment, run tests from the repository root with `python -m pytest backend/tests`.

For local API development, run `python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8765 --reload --reload-dir backend`.
The SQLite database defaults to `backend/data/localloop.sqlite3`. Set `LOCALLOOP_DATABASE_PATH` to override its location.
Startup creates missing tables but does not migrate existing tables. Databases created before the event-planning fields were added require a schema migration or an intentional reset of disposable local test data.
The catalog is empty until event data is added.

Event draft creation and publication are available as application services. Their HTTP write routes remain planned until verified organizer authentication is implemented.

## Authentication foundation

`GET /api/auth/me` verifies an HS256 JWT and returns the subject and role.
The token must contain `sub` (1–64 characters), `role` (`participant` or
`organizer`), `iat`, `exp`, `iss` (`localloop`), and `aud` (`localloop-api`).
Signatures, expiration, issuer, and audience are verified; credentials and
identity must never be accepted from request body fields.

Configure `LOCALLOOP_JWT_SECRET` to a random secret of at least 32 UTF-8 bytes
before making authenticated requests. For example, generate one locally with
`python -c "import secrets; print(secrets.token_urlsafe(48))"` and store it in
your environment or a private secrets file, **not** in Git. Without a configured
secret, authenticated requests fail closed with HTTP 503; public routes still work.

This release only verifies externally issued tokens; user accounts, password
handling, and the token-issuing login endpoint have not been implemented. Do
not use hard-coded test tokens or publish the shared secret to the Expo client.
Organizer-only route dependencies are available for future authenticated
write endpoints, which remain unavailable until fully wired.

## API contract

The draft HTTP API contract is in [`docs/api/openapi.yaml`](docs/api/openapi.yaml).
The health and event discovery GET operations are implemented; other operations are planned.

## Status

Backend foundation is available. Frontend and deployment infrastructure are not yet implemented.
