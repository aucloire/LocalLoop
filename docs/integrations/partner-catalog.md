# LocalLoop Event Catalog API — Partner Integration Guide

**Audience:** Aeriva and CourtSlot developers integrating with LocalLoop.

This document describes how an external service can retrieve LocalLoop's **published event data**. The API is read-only and does not expose individual participants, registrations, or attendance records.

> **Availability:** The endpoints are implemented, but a public HTTPS base URL and production API credentials have **not yet been issued**. LocalLoop will provide them separately once the service is deployed and tested. The examples below describe the API contract, not a live public service.

## Connection and authentication

| Item | Value |
| --- | --- |
| Base URL | **To be provided by the LocalLoop team** (`https://...`) |
| Protocol | HTTPS for external integrations |
| Request/response format | JSON |
| Authentication | `X-API-Key` request header |
| Access level | Read-only published event catalog |

LocalLoop issues a **different API key** to Aeriva and CourtSlot through a private channel. Use the key assigned to your team for every request. Do not send it as a query parameter, use a Bearer/JWT token in its place, include it in mobile apps, or commit it to source control.

### Quick start

Set these variables in your own environment using the base URL and key provided by LocalLoop:

- `LOCALLOOP_BASE_URL`: the HTTPS server address, **without a trailing slash**.
- `LOCALLOOP_API_KEY`: your team's private API key.

```bash
curl --fail-with-body \
  -H "Accept: application/json" \
  -H "X-API-Key: ${LOCALLOOP_API_KEY}" \
  "${LOCALLOOP_BASE_URL}/api/public/events?category=Sports"
```

PowerShell equivalent:

```powershell
$headers = @{ "X-API-Key" = $env:LOCALLOOP_API_KEY; "Accept" = "application/json" }
Invoke-RestMethod -Uri "$env:LOCALLOOP_BASE_URL/api/public/events?category=Sports" -Headers $headers
```

## Endpoints

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/api/public/events` | List published events, sorted by event ID (ascending) |
| `GET` | `/api/public/events/{event_id}` | Retrieve one published event by its positive integer ID |

Both endpoints return **HTTP 200** on success and require `X-API-Key`. The list endpoint returns an `items` array, even when empty. The detail endpoint returns a single event object, **without** an `items` wrapper. Draft, cancelled, and nonexistent events cannot be retrieved.

### List and filter events

`GET /api/public/events` accepts optional query parameters. Multiple filters are combined with **AND**.

| Parameter | Type | Behavior |
| --- | --- | --- |
| `q` | string, max 100 chars | Case-insensitive substring search in event title or description |
| `category` | string, max 64 chars | Case-insensitive exact category match; categories are free-text values |
| `event_format` | `in_person` or `online` | Exact format match |
| `location` | string, max 100 chars | Case-insensitive substring search in the text location |
| `starts_from` | ISO 8601 datetime with timezone | Include events starting **at or after** this instant |
| `starts_before` | ISO 8601 datetime with timezone | Include events starting **before** this instant |

Date bounds are inclusive/exclusive respectively, so they can express a half-open time interval. For example:

```http
GET /api/public/events?event_format=in_person&starts_from=2026-12-01T00:00:00Z&starts_before=2027-01-01T00:00:00Z
X-API-Key: <your-team-key>
```

**Notes:** All time comparisons use UTC instants. Requests with invalid parameter values return HTTP 422. This MVP endpoint does **not** implement pagination; clients should not assume it is suitable for arbitrarily large catalogs.

### Get an event by ID

```http
GET /api/public/events/7
X-API-Key: <your-team-key>
```

An unknown, unpublished, or cancelled event returns HTTP 404 with the same error code, `EVENT_NOT_FOUND`.

## Responses

### Example: list events (`200 OK`)

```json
{
  "items": [
    {
      "id": 7,
      "title": "Community Sports Day",
      "capacity": 40,
      "waitlist_enabled": true,
      "status": "published",
      "category": "Sports",
      "description": "Outdoor activities with local communities",
      "event_format": "in_person",
      "starts_at": "2026-12-05T02:00:00Z",
      "ends_at": "2026-12-05T05:00:00Z",
      "location": "Bandung, West Java",
      "registration_opens_at": "2026-11-25T00:00:00Z",
      "registration_closes_at": "2026-12-04T16:00:00Z"
    }
  ]
}
```

These are illustrative values, not live event records. With no matching events, the response is:

```json
{"items": []}
```

The detail endpoint returns one object with the same fields as an individual item above.

### Event field reference

| Field | Type | Meaning |
| --- | --- | --- |
| `id` | integer | LocalLoop event identifier |
| `title` | string | Published event title |
| `capacity` | integer | **Total** event capacity, **not** the number of available seats |
| `waitlist_enabled` | boolean | Whether the event uses a waitlist; not a queue count |
| `status` | string | Always `published` in this API |
| `category` | string, optional | Free-text event category |
| `description` | string, optional | Event description |
| `event_format` | string, optional | `in_person` or `online` |
| `starts_at` | datetime, optional | Scheduled start in UTC |
| `ends_at` | datetime, optional | Scheduled end in UTC |
| `location` | string, optional | Human-readable event location, not coordinates or a facility ID |
| `registration_opens_at` | datetime, optional | Registration opening instant, UTC |
| `registration_closes_at` | datetime, optional | Registration closing instant, UTC |

The five core fields (`id`, `title`, `capacity`, `waitlist_enabled`, and `status`) are always included. **Optional fields with null values are omitted entirely**, so integrations must handle their absence. Datetime values are returned in ISO 8601 format with UTC timezone information (`Z`).

## Errors

| HTTP status | Error code | When it occurs |
| --- | --- | --- |
| `401 Unauthorized` | `INVALID_API_KEY` | The `X-API-Key` header is absent or the supplied key is invalid |
| `404 Not Found` | `EVENT_NOT_FOUND` | Detail endpoint: event missing, draft, or cancelled |
| `422 Unprocessable Entity` | FastAPI validation response | An event ID or query parameter is invalid |
| `503 Service Unavailable` | `PARTNER_AUTH_UNAVAILABLE` | Partner API authentication is not configured on the LocalLoop server |

Example authentication error:

```json
{"code": "INVALID_API_KEY", "message": "Valid X-API-Key header is required"}
```

Error responses for `401`, `404`, and `503` use flat `code` and `message` fields. `422` uses FastAPI's validation-error structure. On `503`, contact the LocalLoop team rather than retrying with different credentials. On `401`, confirm that your assigned key is being sent in the **header**.

## Integration notes for Aeriva and CourtSlot

**Aeriva:** Published event dates, times, format, category, and text location can provide event context for environmental advisories. The catalog does **not** currently provide latitude/longitude, weather forecasts, or environmental scores. If Aeriva requires coordinates, please agree on a location-resolution contract with LocalLoop first.

**CourtSlot:** Published event dates, times, location, format, and capacity can provide context for facility discovery. The catalog does **not** currently contain CourtSlot facility IDs, booking references, or confirmed reservations. LocalLoop's event capacity is unrelated to a facility's bookable capacity. **Facility availability must never be treated as a reservation confirmation.**

This interface only covers **partner-to-LocalLoop event data retrieval**. LocalLoop's separate requests to Aeriva and CourtSlot will require each team's own API documentation and credentials. Nothing in the event catalog authorizes access to LocalLoop user accounts, participant identities, individual registrations, attendance, or interest responses.

## API specification and support

- Human-readable contract: this document.
- Machine-readable contract: [`docs/api/openapi.yaml`](../api/openapi.yaml).
- Runtime OpenAPI specification: `GET /openapi.json` on the provided LocalLoop server, once deployed.

For your integration, please share which fields you need (especially coordinates or facility identifiers), your expected request frequency, and the API contract LocalLoop should use to call your service. Use your existing inter-group contact channel for questions and credential delivery; **never post API keys publicly**.
