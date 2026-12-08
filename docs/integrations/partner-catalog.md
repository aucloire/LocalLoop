# LocalLoop Event Catalog API — Partner Integration Guide

**Audience:** Aeriva and CourtSlot developers integrating with LocalLoop.

This document describes how an external service can retrieve LocalLoop's **published event data**. The API is read-only and does not expose individual participants, registrations, or attendance records.

> **Availability:** The endpoints are implemented, but a public HTTPS base URL and production API credentials have **not yet been issued**. LocalLoop will provide them separately once the service is deployed and tested. The examples below describe the API contract, not a live public service.

## Connection and authentication

| Item | Value |
| --- | --- |
| Base URL | Intended: `https://localloop.stei.fun` (not yet verified as deployed) |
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
| `location` | string, optional | Human-readable event location, not a facility ID |
| `latitude` | number, optional | WGS84 latitude, −90..90, supplied with longitude |
| `longitude` | number, optional | WGS84 longitude, −180..180, supplied with latitude |
| `venue_type` | string, optional | `indoor`, `outdoor`, `mixed` or `unknown` |
| `courtslot_facility_id` | string, optional | CourtSlot facility associated by the organizer; not a reservation reference |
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

**Aeriva:** Published event dates, times, format, category, optional WGS84 coordinates, and text location can provide event context for environmental advisories. Coordinates may be omitted, and the catalog provides neither forecasts nor environmental scores. If coordinates are absent, the consumer must ask the user to select a location rather than guess.

**CourtSlot:** Published event dates, times, location, format, and capacity can provide context for facility discovery. The optional `courtslot_facility_id` identifies an associated facility, not a verified reservation. The catalog does not contain booking references or confirmed reservations. LocalLoop's event capacity is unrelated to a facility's bookable capacity. **Facility availability must never be treated as a reservation confirmation.**

This interface only covers **partner-to-LocalLoop event data retrieval**. LocalLoop's separate requests to Aeriva and CourtSlot will require each team's own API documentation and credentials. Nothing in the event catalog authorizes access to LocalLoop user accounts, participant identities, individual registrations, attendance, or interest responses.

## API specification and support

- Human-readable contract: this document.
- Machine-readable contract: [`docs/api/openapi.yaml`](../api/openapi.yaml).
- Runtime OpenAPI specification: `GET /openapi.json` on the provided LocalLoop server, once deployed.

For your integration, please share which fields you need (especially coordinates or facility identifiers), your expected request frequency, and the API contract LocalLoop should use to call your service. Use your existing inter-group contact channel for questions and credential delivery; **never post API keys publicly**.

## Coordinate and venue data for environmental integrations

The event API now optionally includes `latitude`, `longitude`, and `venue_type`
when present in an organizer's published event. The coordinate fields are
WGS84 decimal degrees, always supplied **together** (latitude −90..90,
longitude −180..180), and are omitted when not known. `venue_type` is one of
`indoor`, `outdoor`, `mixed`, or `unknown`; omission means it was not provided.
These optional additions do not change the existing required fields or filter
semantics. The free-text `location` field is not a verified geocoding result.
`in_person` does not by itself mean an outdoor event. Aeriva can use published
coordinates plus `starts_at` and `ends_at` for its environmental assessment, or
ask the user to select a location when coordinates are absent. Do not infer
coordinates from the location string or assign a default city center.

## Consumer request practices and service policies

The following distinguishes **LocalLoop's current API behavior** from the
multi-group *target policy* proposed in AERIVA Integration Contract v1.0.0
(2026-11-22). The target is **not evidence** that LocalLoop enforces these
limits today.

| Concern | LocalLoop status and consumer guidance |
| --- | --- |
| Authentication | Every partner request must carry its team's assigned `X-API-Key` in a request header. Keys are independently replaceable. There is no fixed key expiry configured; rotation or revocation may occur. |
| Target rate policy | The shared proposal is **60 requests/minute per API key per service** with `429` and `Retry-After` if exceeded. **The LocalLoop partner catalog does not yet implement or guarantee this quota or a `429` response.** Clients should pace calls and plan for a future published limit. |
| Client timeout | The inter-group integration reference recommends a **10-second total user-request budget** including upstream activity. This is a client/integrator policy; it is not a server availability guarantee. |
| GET retries | A client may retry **once** for transient network faults or HTTP 502/503/504, within its request budget. Do not retry invalid credentials (401), validation errors (422), or nonexistent events (404). Honor `Retry-After` if LocalLoop later provides it. |
| Caching | The shared policy permits caching GET results for **at most five minutes**, or less when the server indicates shorter validity. Events may be edited while in draft, cancelled after publication, or otherwise become unavailable. Keep cache timestamps and refresh as needed. |
| Error shape | LocalLoop currently uses top-level `code` and `message` for 401, 404 and 503 (not the nested error shape proposed for AERIVA/CourtSlot). HTTP 422 returns FastAPI validation details. Do not rely on a nested `error` object when calling LocalLoop. |
| Content and updates | Results are published-only snapshots. They are not guaranteed to remain published, and the API provides no webhook, `ETag`, pagination or freshness header contract. The absence of a field is different from an explicit value. |

The intended HTTPS hostname is `https://localloop.stei.fun`. This is the
planned external deployment address; **do not treat it as a verified working
host until the LocalLoop team confirms deployment and a successful authenticated
request from outside the local network**. AERIVA and CourtSlot should obtain
production credentials privately and should not embed them into Expo or other
public client bundles.
