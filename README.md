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

The FastAPI backend exposes `GET /api/health`, `GET /api/events`, `GET /api/events/{event_id}`, `GET /api/auth/me`, `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/events/{event_id}/registrations`, and `DELETE /api/events/{event_id}/registrations/me`.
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

## Account registration and login

`POST /api/auth/register` creates participant accounts with normalized email
addresses and salted Argon2id password hashes. Passwords must contain 12–128
characters. The response never includes password hashes. Public clients cannot
register organizer accounts; organizer provisioning is a separate trusted
administrative operation that is not implemented yet.

`POST /api/auth/login` accepts an email and password and returns a one-hour JWT
(`access_token`, `token_type`, `expires_in`). The token can be sent as
`Authorization: Bearer <token>` to `GET /api/auth/me`. Login requires the
server-only `LOCALLOOP_JWT_SECRET` described above; never embed it in Expo.

Rate limiting, email verification, password reset, and token revocation are not
yet implemented. Protect public login and registration with appropriate rate
limits before deploying to the internet. The base JWT verification layer is stateless; participant registration and
cancellation now require matching live account records. Other write routes
will use the same account-backed authorization boundary.

Organizer-only route dependencies are available for future authenticated
write endpoints, which remain unavailable until fully wired.

## Participant registration HTTP API

Authenticated participant accounts can register for published events with
`POST /api/events/{event_id}/registrations` using a JSON body such as
`{"join_waitlist": true}`. Omit the flag or set it to false to request a
confirmed seat only. The response contains the registration ID, event ID,
and `confirmed` or `waitlisted` status.

`DELETE /api/events/{event_id}/registrations/me` cancels the authenticated
participant's active registration. Repeated cancellation returns 204 if a
previous cancelled registration exists. Both routes derive the user ID from
a verified JWT and check its matching account and role in the database;
clients cannot specify another participant's identity.

`PATCH /api/events/{event_id}/reconfirmation/me` records the confirmed
participant's attendance intention (`attending`, `not_attending`, or `unsure`).
It never cancels the registration, including for `not_attending` and unanswered
responses. Repeated identical responses are idempotent.

`POST /api/waitlist-offers/{offer_id}/accept` accepts an unexpired seat offer
owned by the authenticated participant. Other participants receive 404 without
revealing the offer's ownership; expired or unavailable offers return 409.
Both routes use account-backed JWT authentication.

Organizer check-in and event-management write routes remain planned.

## API contract

The draft HTTP API contract is in [`docs/api/openapi.yaml`](docs/api/openapi.yaml).
Health, event discovery, account authentication, and participant registration
and cancellation, reconfirmation, and offer acceptance operations are
implemented. Organizer-write HTTP operations remain planned.

## Status

Backend foundation is available. Frontend and deployment infrastructure are not yet implemented.
