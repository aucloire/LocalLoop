# LocalLoop partner event catalog

Read-only published event metadata for external services, including AERIVA and CourtSlot. This API is distinct from the mobile-user API and does not expose individual accounts, registration records, attendance, or interest answers.

## Connection and authentication

Base URL: `https://localloop.stei.fun`. Use HTTPS and the `X-API-Key` header. Obtain the key assigned to your service privately from the LocalLoop maintainers. Keys are distinct per partner and may be rotated or revoked. Never embed them in mobile code, query strings, logs, or source control. A user bearer JWT is not a partner API key.

```bash
curl --fail-with-body \
  -H "Accept: application/json" \
  -H "X-API-Key: ${LOCALLOOP_API_KEY}" \
  "https://localloop.stei.fun/api/public/events?category=Sports"
```

PowerShell (set the key privately in the environment first):

```powershell
$headers = @{ 'X-API-Key' = $env:LOCALLOOP_API_KEY; Accept = 'application/json' }
Invoke-RestMethod 'https://localloop.stei.fun/api/public/events?category=Sports' -Headers $headers
```

## Endpoints

| Method | Path | Response |
| --- | --- | --- |
| GET | `/api/public/events` | `200`, object with `items` array ordered by ascending event ID |
| GET | `/api/public/events/{event_id}` | `200`, single event object; positive integer ID |

Both return only published events (which can include completed events). Draft, cancelled and unknown events are not returned. No pagination contract is provided; filter the catalog where possible.

### Filters

Multiple filters are combined with AND.

| Parameter | Behavior |
| --- | --- |
| `q` | Case-insensitive substring in title/description; max 100 characters |
| `category` | Case-insensitive exact free-text category; max 64 characters |
| `event_format` | `in_person` or `online` |
| `location` | Case-insensitive substring; max 100 characters |
| `starts_from` | Zoned ISO 8601; inclusive lower bound |
| `starts_before` | Zoned ISO 8601; exclusive upper bound |

Example: `/api/public/events?event_format=in_person&starts_from=2026-12-01T00:00:00Z&starts_before=2027-01-01T00:00:00Z`. A list without matches returns `{"items":[]}`.

### Event fields

| Field | Meaning |
| --- | --- |
| `id`, `title`, `status` | Event ID, title, always `published` |
| `capacity`, `waitlist_enabled` | Total capacity and whether waitlist is enabled, not remaining seats or queue size |
| `category`, `description` | Free-text metadata |
| `event_format` | `in_person` or `online` |
| `starts_at`, `ends_at` | UTC event schedule |
| `location` | Text location, not a verified address |
| `latitude`, `longitude` | Paired WGS84 coordinates (when known) |
| `venue_type` | `indoor`, `outdoor`, `mixed`, or `unknown` |
| `courtslot_facility_id` | Associated facility, not a reservation ID |
| `registration_opens_at`, `registration_closes_at` | Registration window in UTC |
| `poster_file` | Optional poster file reference |
| `poster_focus_x`, `poster_focus_y` | Poster framing focus coordinates; defaults to 0.5 each |
| `poster_zoom` | Poster framing zoom; defaults to 1.0 |

The required core fields are `id`, `title`, `status`, `capacity`, `waitlist_enabled`. Both null values and values equal to their response-model defaults are omitted by the partner routes. Clients must tolerate absent optional poster metadata; when framing values are absent, use the defaults above. Consult the runtime schema for the complete response model and any newer optional fields. Timestamps use UTC ISO 8601. Latitude/longitude are supplied together when known (ranges −90..90 and −180..180).

Example detail response (illustrative, not an actual event):

```json
{
  "id": 7,
  "title": "Community Sports Day",
  "capacity": 40,
  "waitlist_enabled": true,
  "status": "published",
  "category": "Sports",
  "event_format": "in_person",
  "starts_at": "2026-12-12T02:00:00Z",
  "ends_at": "2026-12-12T05:00:00Z",
  "location": "Bandung, West Java"
}
```

## Errors and client behavior

| Status | Code | Meaning |
| --- | --- | --- |
| 401 | `INVALID_API_KEY` | Missing or invalid partner key |
| 404 | `EVENT_NOT_FOUND` | Unknown or nonpublished event |
| 422 | FastAPI validation details | Invalid parameter or ID |
| 503 | `PARTNER_AUTH_UNAVAILABLE` | Partner authentication not configured |

Application errors use top-level `code` and `message`; validation errors use FastAPI's structure. The gateway may also reject excessive traffic independently. The inter-group target of 60 requests/minute/key is **not** an enforced per-key quota in the Core catalog. Pace requests, use a bounded ten-second client budget, retry transient GET failures at most once and honor `Retry-After` when supplied. Do not retry 401/404/422 automatically. Cache for at most five minutes or less when required; do not assume a freshness header, webhook or ETag contract.

## Using event context

- AERIVA consumers should use actual paired coordinates and the event schedule. Do not infer a point from a city or assume all in-person activities are outdoors.
- CourtSlot consumers may use the facility reference and event schedule. Event participant capacity is not facility booking capacity; neither an association nor an available slot is a reservation.
- Demonstration listings contain simulated participation/registration information and may describe fictional activities. Treat the description's provenance disclosure as part of the record.

See [runtime OpenAPI](https://localloop.stei.fun/openapi.json) and [repository OpenAPI](../api/openapi.yaml). The [context integration guide](../../integration/README.md) documents the opposite direction: LocalLoop consuming provider APIs. Contact maintainers privately for keys and report integration issues without including secrets.
