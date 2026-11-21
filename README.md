# LocalLoop

LocalLoop is an event discovery and participation management platform for local communities. Participants discover and register for events; organizers manage capacity, attendance, and audience insights.

## Project components

- `backend/` — FastAPI modular monolith for the participation lifecycle.
- `frontend/` — React Native (Expo) mobile application.
- `infra/` — Docker Compose, Nginx, and Cloudflare Tunnel configuration.
- `docs/` — Architecture notes and API documentation.

## Core capabilities

- Event registration, cancellation, and capacity enforcement.
- Waitlist management and seat recovery.
- Attendance reconfirmation and event check-in.
- Participation reporting and aggregated audience insights.

## Technology stack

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
Startup initializes a fresh SQLite database, but never silently migrates an existing older database. Use the explicit migration CLI below before restarting against legacy data.
The catalog is empty until event data is added.

Organizers can create drafts with `POST /api/events` and publish them using
`POST /api/events/{event_id}/publish`. Only an account-backed organizer identity
can use these routes; only the event owner can publish or check participants in.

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
characters. The response never includes password hashes. A signup can select
`role: "participant"` or `role: "organizer"`; the API defaults to participant
for legacy clients. Account registration supports selecting exactly one role.
Each account has exactly one role, and it cannot be switched via the Profile UI
or public HTTP API. Organizer accounts may manage **only their own events**;
there is no multi-role membership or self-promotion of existing accounts.

`POST /api/auth/login` accepts an email and password and returns a one-hour JWT
(`access_token`, `token_type`, `expires_in`). The token can be sent as
`Authorization: Bearer <token>` to `GET /api/auth/me`. Login requires the
server-only `LOCALLOOP_JWT_SECRET` described above; never embed it in Expo.

Email verification, password reset, and token revocation are not yet
implemented. The SQLite-backed request limiter below provides basic abuse
protection; add complementary reverse-proxy/edge limits before public exposure.
The base JWT verification layer is stateless; participant registration and
cancellation now require matching live account records. Organizer write routes also require a matching current account role.

## Authentication rate limiting

Public endpoints use durable fixed-window counters stored in SQLite:

- `POST /api/auth/register`: 10 valid requests per client address per 30 minutes.
- `POST /api/auth/login`: 30 valid requests per client address per 10 minutes,
  and 10 per normalized email address per 15 minutes. Both limits must allow
  the request. Successful logins also count; failed logins count.

Requests exceeding a limit return HTTP 429, a flat `RATE_LIMITED` response,
and `Retry-After` (seconds). IP and email identifiers are SHA-256 hashed with
separate namespaces before storage; raw addresses and emails are not saved in
the counters. Expired buckets are cleaned on later authentication attempts.
Requests failing body validation (HTTP 422) are not counted. This limiter
provides basic protection, not distributed-attack prevention: add limits at the
edge/reverse proxy and secure the proxy trust configuration before deployment.

Client identity comes from the ASGI connection address, not an untrusted
`X-Forwarded-For` request header. Behind a reverse proxy, configure the server
to trust forwarded headers **only from known proxy IPs**; otherwise clients may
share a bucket or spoof their addresses. A shared public IP (such as a campus
network) also shares its per-address counter.

## Trusted organizer provisioning

The public registration route also permits organizer signup. The older trusted
CLI is optional for provisioning an organizer without HTTP. Run the
interactive local CLI from the repository root against the **same SQLite file**
used by FastAPI (stop the local API while provisioning):

```powershell
Push-Location backend
.\.venv\Scripts\python.exe -m app.cli.provision_organizer --database data/localloop.sqlite3 --email organizer@example.com
Pop-Location
```

The CLI prompts for a password without displaying it. It cannot promote an
existing participant or overwrite an existing user; duplicate emails are
rejected. Do not expose this CLI as an HTTP endpoint or run it with an
untrusted database path. Use the organizer's email and password with the
existing `/api/auth/login` endpoint to obtain their JWT. For another database,
pass its explicit path in `--database`.

The account-backed organizer authorization dependency checks both the JWT role
and the current database account, rejecting deleted or mismatched accounts.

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

`GET /api/waitlist-offers/me` returns the authenticated participant's
unexpired pending offers, each containing an offer ID, event ID, pending status,
and UTC expiry time. Only the caller's offers are visible. This read-only query
does not expire old offers or allocate new ones; those state transitions happen
in existing participation operations. It can return `{"items": []}` when
there are no pending offers.

`POST /api/waitlist-offers/{offer_id}/accept` accepts an unexpired seat offer
owned by the authenticated participant. Other participants receive 404 without
revealing the offer's ownership; expired or unavailable offers return 409.
Both routes use account-backed JWT authentication.

Organizer check-in is available via `POST /api/events/{event_id}/checkins`
with a `participant_id` in the body. Only the owning organizer can check in
confirmed participants; duplicate check-ins are idempotent.

## SQLite schema migrations

The database tracks its schema version in `schema_migrations`. An empty new
local database is initialized automatically; an existing pre-migration database
**must be upgraded explicitly**. LocalLoop will refuse to start against an
unversioned or incompatible database rather than silently altering it.

Stop Uvicorn and any other process using the SQLite file, then **back up your
existing database** before upgrading. For the default local database on Windows
PowerShell, run these commands from the repository root:

```powershell
$database = ".\backend\data\localloop.sqlite3"
if (Test-Path $database) {
    Copy-Item $database "$database.backup-$(Get-Date -Format 'yyyyMMdd-HHmmss')"
}
Push-Location backend
.\.venv\Scripts\python.exe -m app.cli.migrate --database data/localloop.sqlite3
.\.venv\Scripts\python.exe -m app.cli.migrate --database data/localloop.sqlite3 --check
Pop-Location
```

If `LOCALLOOP_DATABASE_PATH` points somewhere else, **back up and migrate that
exact file** instead. Never use the unrelated STB PocketBase database.
The command performs SQLite DDL inside an explicit transaction; on failure it
rolls back and does not stamp the schema as migrated. Running it again against
a current database is safe. The `--check` option is read-only and exits with a
failure if the database is missing or requires an upgrade.

Migrations reconcile legacy event columns, create application tables, and
restore required indexes. Version 5 includes authentication rate limits, event
metadata, account names, and consented interest responses. Existing event and
participation data is preserved, but arbitrary manual schema changes or corrupt
databases are not repaired. Verify a backup before upgrading persistent data.

## API contract

The draft HTTP API contract is in [`docs/api/openapi.yaml`](docs/api/openapi.yaml).
Health, event discovery, account authentication, and participant registration
and cancellation, reconfirmation, and offer acceptance operations are
implemented. Organizer event creation, publication, and check-in routes are
also implemented. The partner API-key catalog is implemented.

## Event planning, catalog filters, and CI

GitHub Actions runs the full backend test suite, API contract checks, and a
SQLite migration smoke test on pull requests and pushes to `main`.
Review `.github/workflows/backend-ci.yml` before requiring the CI check for PRs.
No workflow deploys to the STB.

Organizer event drafts now accept `category` (up to 64 characters), `description`
(up to 2,000 characters), and optional offset-aware `registration_opens_at` /
`registration_closes_at` fields. `PATCH /api/events/{id}` edits drafts owned by
the authenticated organizer; published events are intentionally immutable through
this endpoint to avoid silently changing booked participants' plans. `POST
/api/events/{id}/cancel` requires a reason, cancels active registrations and
pending seat offers atomically, and preserves all history and check-ins.
Cancellation cannot be undone through the API.

The public catalog includes the added category, description, format, UTC
schedule, location, and registration-window details when available. `GET
/api/events` accepts optional `q`, `category`, `event_format`, `location`,
`starts_from`, and `starts_before` filters; time bounds are offset-aware
RFC 3339 timestamps and use a half-open interval. The list remains unpaginated
at MVP scale; add pagination before expecting large catalogs.

`POST /api/events/{id}/registrations` now honors the configured registration
window. A missing opening/closing timestamp imposes no bound. Reconfirmation,
check-in, and waitlist acceptance retain their existing service rules.

**Database upgrade:** Stop Uvicorn, back up the exact SQLite file currently in
use, then run `python -m app.cli.migrate --database <path>` from `backend/`.
`--check` must report the current schema version (7) before restarting. Existing databases
are not silently migrated on startup. Do not modify unrelated STB databases.

## Partner catalog API (Aeriva and CourtSlot)

`GET /api/public/events` and `GET /api/public/events/{event_id}` expose only
published, non-cancelled event catalog data to named partner services. The
endpoints require an `X-API-Key` HTTP header, **not** a participant/organizer JWT.
They support the same search filters and event response fields as their
`/api/events` equivalents; no user accounts, participant IDs, individual
registrations, interest responses, or check-ins are returned. These read-only
endpoints do not require additional database tables.

Set `LOCALLOOP_PARTNER_AERIVA_API_KEY` and
`LOCALLOOP_PARTNER_COURTSLOT_API_KEY` to **different**, randomly generated
secrets of at least 32 UTF-8 bytes. You can configure either team initially,
but if both are configured they must be unique and strong. Missing or invalid
request credentials return HTTP 401; missing/invalid server-side key
configuration returns 503. Keys must never be committed to Git, put in a
mobile app, sent in query parameters, or shared between teams. Rotate the
team's server key to revoke its access. HTTPS is required before distributing
keys to external teams.

See [`docs/integrations/partner-catalog.md`](docs/integrations/partner-catalog.md)
for the partner-facing API contract, request examples, and response semantics.

## Account profiles, registration history, and organizer read APIs

`POST /api/auth/register` now optionally accepts `full_name` (1–120 visible
characters after trimming). Existing accounts have `null` names until set.
`GET /api/users/me` returns the live account ID, email, display name and stored
single role; `PATCH /api/users/me` accepts only `{ "full_name": "Your Name" }`
or `null` to clear it. It cannot modify email or role. Unlike the legacy
JWT-only `/api/auth/me`, the new profile checks the current database record.

Participant-only:

- `GET /api/registrations/me` — all own registrations, including cancelled history,
  most recent first, and the event's status, reconfirmation and check-in info.
- `GET /api/registrations/me/{registration_id}` — a single own registration;
  other people's IDs return 404.

Organizer-only:

- `GET /api/organizer/events` — own draft, published and cancelled events.
- `GET /api/organizer/events/{event_id}` — own event detail, including editable
  draft fields, schedule, registration windows, and cancellation reason.
- `GET /api/organizer/dashboard` — own event and participation counts.
- `GET /api/events/{event_id}/participants` — own event roster with participant
  IDs, optional names, registration states, reconfirmation and check-in; no emails.
- `GET /api/events/{event_id}/participation-summary` — owner-only capacity,
  registrations, pending offers, reconfirmation and attendance totals. This is
  operational reporting, distinct from privacy-aggregated Audience Evidence.

All read endpoints reject nonexistent/stale accounts and enforce the immutable
single stored role. The event roster is not accessible through the public or
partner catalog. Lists are currently unpaginated for the MVP.

**Schema migration:** Stop the API, back up the exact SQLite file, and run the
existing `app.cli.migrate --database <path>` command followed by `--check`.
The expected schema version is **7**. Existing profiles are preserved; the
`users.full_name` column is nullable. Old databases do not upgrade at startup.

### Local environment file

The repository now contains `.env.example` with **no actual credentials**.
Copy it to an ignored `.env` file and replace blank secret values with long,
random secrets. FastAPI deliberately does not auto-read `.env` files. For local
PowerShell development, load simple unquoted `KEY=value` entries into the
current process before starting Uvicorn:

```powershell
Copy-Item .env.example .env  # first-time setup; edit .env before loading
Get-Content .env | ForEach-Object {
    if ($_ -match '^([A-Z][A-Z0-9_]*)=(.*)$') {
        [Environment]::SetEnvironmentVariable($matches[1], $matches[2], 'Process')
    }
}
```

The same environment variable names are reserved for Docker Compose configuration.
Never commit `.env`, real secrets, or a production database. Empty secret values
do **not** enable authentication and must be replaced before API usage.

## Audience Insights & Evidence

Organizers can add up to three immutable single-choice interest questions to an
owned **draft** event using `POST /api/events/{event_id}/interest-questions`.
Published questions can be read with `GET /api/events/{event_id}/interest-questions`,
while own draft questions can be viewed through
`GET /api/organizer/events/{event_id}/interest-questions`.

Participants may include `interest_consent: true` and optional `interest_answers`
when registering. Registration without answers still works, and nonconsented or
invalid answers are rejected atomically. Participants may permanently erase
answers via `DELETE /api/registrations/me/{registration_id}/interest-answers`.

Organizers can access `GET /api/events/{event_id}/audience-summary` for
registration trends, reconfirmation and attendance totals, and `GET
/api/events/{event_id}/audience-evidence` for a **private** aggregated evidence
response. These endpoints never expose individual interest responses. Counts
for a question are fully suppressed when fewer than five consenting active
registrations respond or any nonempty option group is smaller than five.
Attendance rates and no-show counts are withheld until a published event ends.
The separate Aeriva/CourtSlot partner catalog remains event-metadata-only.

Read [`docs/audience/insights-and-evidence.md`](docs/audience/insights-and-evidence.md)
for request examples, field definitions, consent semantics, and privacy limits.

## In-app notifications and reconfirmation reminders

`GET /api/notifications/me` provides an account-private message inbox, with
optional unread-only filtering and up to 100 results per request.
`PATCH /api/notifications/me/{notification_id}/read` marks an owned message
read, idempotently. Registrations, waitlist seat offers, offer acceptances,
event cancellation, and check-in produce messages in the same transaction as
the domain operation. An owner can use
`POST /api/events/{event_id}/reconfirmation-reminders` to send one in-app
reminder to each currently confirmed participant who has not reconfirmed.
No SMS, email, mobile push delivery, or scheduled reminders are implemented.

**Database upgrade:** The `notifications` table is introduced in schema version
**6**. Stop the API, back up the active SQLite database, run the explicit
migration CLI, then check schema readiness before restarting.
See [`docs/notifications/inbox.md`](docs/notifications/inbox.md) for the
request/response contract, privacy boundaries, and behavior details.

## External context integrations

The LocalLoop partner-facing catalog is implemented. Outbound Aeriva advisories
and CourtSlot facility availability cannot yet be called because the partners'
actual endpoints, authentication and response schemas have not been supplied.
See [`docs/integrations/consuming-partner-apis.md`](docs/integrations/consuming-partner-apis.md)
for the exact contract information needed. Do not represent placeholder or
unconfigured integrations as live services.

**Data storage:** Interest questions, consented answers, and privacy-safe
reports use the database managed by `app.cli.migrate`. The current schema
version is **5**; existing databases require an explicit migration and backup.

## Event coordinates and environmental context

Event drafts and organizer edits support optional WGS84 `latitude` and
`longitude` together, with an optional `venue_type` (`indoor`, `outdoor`,
`mixed`, `unknown`). Published event catalog responses expose these fields
when present. Existing events without coordinates remain valid. SQLite schema
version 7 adds these nullable columns; back up the active database and run the
explicit migration with Uvicorn stopped before restarting the API.

The separate `integration/` service fetches published LocalLoop event data and
prepares server-side calls to AERIVA's environmental assessment and time-window
recommendation endpoints. It runs outside the STB and preserves unavailable or
insufficient-data results without blocking registrations. See
[`integration/README.md`](integration/README.md) for API usage and configuration.
The AERIVA service and credentials are not available yet; tests use mocked
responses, not a live partner integration.
