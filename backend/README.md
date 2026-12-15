# LocalLoop Core API

Core owns accounts, events, registration lifecycle, attendance, consented interest responses, audience aggregates, notifications, and poster metadata. It is a FastAPI application backed by SQLAlchemy and SQLite. The separate [context service](../integration/README.md) consumes external APIs; Core does not need their outbound credentials.

## Local setup

Requirements: Python 3.11+ and Git. Run from the repository root in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e './backend[dev]'
$env:LOCALLOOP_DATABASE_PATH = Join-Path (Get-Location) 'backend/data/localloop.sqlite3'
New-Item -ItemType Directory -Force -Path (Split-Path $env:LOCALLOOP_DATABASE_PATH) | Out-Null
$env:LOCALLOOP_JWT_SECRET = python -c "import secrets; print(secrets.token_urlsafe(48))"
python -m app.cli.migrate --database "$env:LOCALLOOP_DATABASE_PATH"
python -m app.cli.migrate --database "$env:LOCALLOOP_DATABASE_PATH" --check
python -m uvicorn app.main:app --host 127.0.0.1 --port 8765
```

Use a private, stable JWT secret for a persistent environment; changing it invalidates existing sessions. The example generates a local development secret for the current shell. Keep secrets out of logs and version control. FastAPI does not load `.env` automatically; set process variables or use [Docker Compose](../infra/README.md#local-verification). On another OS, activate the virtual environment using its platform-specific command.

| Variable | Purpose |
| --- | --- |
| `LOCALLOOP_DATABASE_PATH` | SQLite path; defaults to `backend/data/localloop.sqlite3` |
| `LOCALLOOP_JWT_SECRET` | Private signing secret (at least 32 bytes) |
| `LOCALLOOP_PARTNER_AERIVA_API_KEY` | Optional inbound API key issued to AERIVA |
| `LOCALLOOP_PARTNER_COURTSLOT_API_KEY` | Optional inbound API key issued to CourtSlot |
| `LOCALLOOP_MEDIA_DIR` | Optional poster storage override; defaults to `event-posters` beside the database |

## API usage

Local base URL: `http://127.0.0.1:8765`. Production: `https://localloop.stei.fun`. See runtime `/docs` and `/openapi.json`, and the repository [OpenAPI contract](../docs/api/openapi.yaml) (runtime schema is authoritative for newer endpoints).

| Area | Representative endpoints |
| --- | --- |
| Health | `GET /api/health` |
| Accounts and profile | `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/auth/me`, `GET /api/users/me`, `PATCH /api/users/me` |
| Public catalog | `GET /api/events`, `GET /api/events/{event_id}` |
| Organizer | `GET /api/organizer/events`, `GET /api/organizer/events/{event_id}`, `GET /api/organizer/dashboard`, `POST /api/events` |
| Lifecycle | `PATCH /api/events/{event_id}`, `POST /api/events/{event_id}/publish`, `PATCH /api/events/{event_id}/published`, `POST /api/events/{event_id}/cancel` |
| Participation | `POST /api/events/{event_id}/registrations`, `GET /api/registrations/me`, `GET /api/registrations/me/{registration_id}`, `DELETE /api/events/{event_id}/registrations/me` |
| Seat offers | `GET /api/waitlist-offers/me`, `POST /api/waitlist-offers/{offer_id}/accept` |
| Roster and attendance | `GET /api/events/{event_id}/participants`, `GET /api/events/{event_id}/participation-summary`, `PATCH /api/events/{event_id}/reconfirmation/me`, `POST /api/events/{event_id}/checkins` |
| Interest questions | `POST /api/events/{event_id}/interest-questions`, `GET /api/events/{event_id}/interest-questions`, `GET /api/organizer/events/{event_id}/interest-questions` |
| Audience | `GET /api/events/{event_id}/audience-summary`, `GET /api/events/{event_id}/audience-evidence`, `DELETE /api/registrations/me/{registration_id}/interest-answers` |
| Inbox | `GET /api/notifications/me`, `PATCH /api/notifications/me/{notification_id}/read`, `POST /api/events/{event_id}/reconfirmation-reminders` |
| Posters | `GET /api/events/{event_id}/poster`, `GET/PUT/DELETE /api/organizer/events/{event_id}/poster`, `PATCH /api/organizer/events/{event_id}/poster/framing` |
| Partners | `GET /api/public/events`, `GET /api/public/events/{event_id}` |

Public event reads and account registration/login do not require a user token. Other mutations and private data require a valid `Authorization: Bearer <access_token>` with the appropriate role and ownership. Partner reads use a distinct `X-API-Key`. Password hashes use Argon2id; JWTs expire after one hour and there is no refresh-token flow. Authentication rate limits are enforced using SQLite-backed counters; exceeding a limit returns HTTP 429 with `Retry-After`. Capacity and waitlist rules are enforced on the server, not by trusting client state.

Example public read:

```powershell
Invoke-RestMethod 'http://127.0.0.1:8765/api/events?category=Sports'
```

For protected calls, obtain a token through login and keep it in a private session. Use actual event and question IDs returned by the API. Consult [audience](../docs/audience/insights-and-evidence.md), [notifications](../docs/notifications/inbox.md), and [partner catalog](../docs/integrations/partner-catalog.md) for specialized behavior.

## Database and media

The current SQLite schema version is 10. Migrations are explicit for existing databases; check readiness with `app.cli.migrate --check`. Stop writers and create a verified backup before upgrading an existing database. Never delete a database to resolve a schema mismatch. Poster files live alongside the database by default; a full data backup must include both SQLite and the media directory. See [deployment recovery](../infra/README.md#operations-and-recovery) for production.

## Demonstration data

Run in the activated local environment, with the server stopped. The following creates a separate temporary database, not the production database:

```powershell
$demoDir = Join-Path $env:TEMP "localloop-demo-$([guid]::NewGuid())"
New-Item -ItemType Directory $demoDir | Out-Null
$demoDb = Join-Path $demoDir 'localloop.sqlite3'
$env:LOCALLOOP_MEDIA_DIR = Join-Path $demoDir 'event-posters'
python -m app.cli.migrate --database "$demoDb"
python -m app.cli.seed_demo --database "$demoDb" --dry-run
python -m app.cli.seed_demo --database "$demoDb" --apply
python -m app.cli.seed_demo --database "$demoDb" --dry-run
```

The dry-run validates the dataset and rolls back without persisting records or files. Apply prompts for two distinct passwords (12–128 characters): one shared by the eight fictional organizers, and one for `localloop.demo.participant01@example.com`. Organizer emails follow `localloop.demo.organizer01@example.com` through `localloop.demo.organizer08@example.com`; other participants have random undisclosed passwords. Repeated seeding returns `already_seeded`; partial identity collisions fail closed. It never resets existing records.

The catalog combines 26 public-source event listings and 14 fictional scenarios. All accounts and participation metrics are simulated. Original artwork is explicitly unofficial or fictional; not all source listings establish occurrence or exact times. The dataset has no seeded external availability, coordinates, or provider bookings. The date-relative scenarios depend on the first seeding date. Seed counts beyond events/accounts/posters depend on the registration windows and current date.

To run Core against that demo database in the same shell:

```powershell
$env:LOCALLOOP_DATABASE_PATH = $demoDb
python -m uvicorn app.main:app --host 127.0.0.1 --port 8765
```

For a production seed, use the deployed image, maintenance lock, verified database and media backups, and an explicit operator-approved offline apply. Do not copy a temporary database over production or run the seeder on startup.

## Tests and source layout

```powershell
python -m pytest backend/tests -q
```

- `app/api/`: HTTP routes and request/response models.
- `app/application/`: use cases, business rules and transactional operations.
- `app/domain/`: domain models.
- `app/infrastructure/`: SQLite, authentication, migrations and rate limiting.
- `app/cli/`: explicit administrative commands.
- `tests/`: automated regression and contract tests.

See [Backend CI](../.github/workflows/backend-ci.yml) for the complete Python test and migration checks.
