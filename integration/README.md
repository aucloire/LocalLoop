# LocalLoop contextual planning service

The standalone FastAPI service combines LocalLoop event metadata with CourtSlot
facility discovery and availability, and AERIVA environmental advisories. It
has no database and does not perform reservations or change event registrations.
The service can run locally or in a separate container on the STB under the
course staff approval reported by the team. See [STB deployment](../infra/README.md).

## Configuration

| Environment variable | Purpose |
| --- | --- |
| `LOCALLOOP_API_BASE_URL` | `https://localloop.stei.fun`, or a loopback Core API for local development |
| `AERIVA_BASE_URL` | `https://apayapapaya.stei.site` |
| `LOCALLOOP_AERIVA_API_KEY` | Outbound credential issued by AERIVA |
| `COURTSLOT_BASE_URL` | `https://courtslot.stei.fun` |
| `LOCALLOOP_COURTSLOT_API_KEY` | Outbound credential issued by CourtSlot |
| `LOCALLOOP_GEOAPIFY_API_KEY` | Optional free Geoapify geocoding credential |

Keep credentials in a private server environment. The Core API's incoming
`LOCALLOOP_PARTNER_*_API_KEY` variables are not outbound credentials. The
integration process does not automatically load `.env`. Public upstreams must
use HTTPS; loopback HTTP is allowed for development. Compose uses the exact
private Core address `http://core:8765`, which is permitted only for Core.

From the repository root in an activated Python environment:

```powershell
python -m pip install -e './integration[dev]'
$env:LOCALLOOP_API_BASE_URL = 'http://127.0.0.1:8765'
$env:AERIVA_BASE_URL = 'https://apayapapaya.stei.site'
$env:COURTSLOT_BASE_URL = 'https://courtslot.stei.fun'
$env:LOCALLOOP_AERIVA_API_KEY = [System.Net.NetworkCredential]::new('', (Read-Host 'AERIVA API key' -AsSecureString)).Password
python -m uvicorn localloop_context.main:app --host 127.0.0.1 --port 8780
```

Supply the CourtSlot credential in the same way when available. Missing keys
return explicit unavailable results. To use the deployed Core instead of the
local Core, set its public HTTPS URL before launching the service.

## API

Swagger UI: `http://127.0.0.1:8780/docs`. All data routes require a valid
LocalLoop user token (`Authorization: Bearer <access_token>`). The planning
route requires an organizer account. Health and API documentation are public.

| GET route | Purpose |
| --- | --- |
| `/api/context/health` | Service health (not upstream health) |
| `/api/context/facilities` | CourtSlot catalog with `city`, `type`, paired `lat`/`lon`, `radius_km`, `limit`, `cursor` |
| `/api/context/facilities/{facility_id}` | Facility detail |
| `/api/context/facilities/{facility_id}/availability` | Aggregate 60-minute slots; `start`, `end` required |
| `/api/context/planning/environment/{kind}` | Organizer preview with `lat`, `lon`, `start`, `end` before publication |
| `/api/context/events/{event_id}/{kind}` | Environmental context for a published event |

Environment `kind` is `assessment`, `recommendations`, or `planning-data`.
Time queries use ISO 8601 with a timezone, inclusive start and exclusive end.
Availability requests support up to 31 days. Environmental preview supports up
to five days within AERIVA's forecast horizon (current UTC hour to the end of
the fifth UTC calendar day, including today). Out-of-horizon responses are
reported as insufficient data. Event context skips online or indoor events and
missing schedules or coordinates; unknown venue classification is not assumed
to be indoor or outdoor.

Successful and degraded data responses contain `status`, `source`, `cached`,
`data`, optional `reason` and `retry_after_seconds`; event context also contains
`event_id`. Status `available` means the requested data is available, not that a
venue is free or that environmental conditions are safe. Empty catalogs and slot
lists are valid results. `insufficient_data`, `not_applicable`, and `unavailable`
are distinct states; partial environmental results retain nullable indicators.
Unknown events and facilities return 404, invalid input returns 400/422,
invalid user authentication returns 401, and disallowed roles return 403.

## Optional venue geocoding

`POST /api/context/planning/geocode` requires an organizer token and a JSON
body such as `{"query":"Jalan Ganesha, Bandung"}`. It performs a read-only
address lookup against Geoapify. Results contain `data.items` (label, latitude
as `lat`, longitude as `lon`, result type and confidence) and `data.attribution`.
Only Indonesian OpenStreetMap amenity, building and street matches are returned;
city or region centroids are not substituted for a venue. An empty list is a
valid no-match result. The caller must let the organizer confirm a match,
identify street-level results as approximate, and never auto-select a result.
A manually entered venue without confirmed coordinates is still valid.

Create a free key at https://myprojects.geoapify.com/ and set
`LOCALLOOP_GEOAPIFY_API_KEY` privately. The free plan currently permits 3,000
credits/day and five requests/second (https://www.geoapify.com/pricing/).
This adapter uses one provider request per submitted search, no automatic retry,
no server-side search cache, and a per-process rolling limit of 2,000 attempts
per 24 hours and four per second. Counters reset on restart; monitor the actual
provider quota and use a single active instance. Missing credentials, quota
exhaustion and outages return a nonblocking unavailable result.

Only the submitted venue query is shared with Geoapify, not user tokens or
account data. Do not enter personal or private addresses without authorization.
Do not enable upstream HTTP URL logging (the provider key is a query parameter).
Display the returned Geoapify and OpenStreetMap attribution links beside search
results and wherever the geocoded event location is reused, including published
catalog documentation. This utility does not replace either partner API.

## Reliability and security

The service validates LocalLoop access tokens through `/api/auth/me`. Only that
Core route receives the user token; partner requests receive the respective
server-side API key, never the token or account data. Published event metadata
is retrieved from `/api/events/{event_id}` without the user token. URLs are
configured on the server; callers cannot supply upstream hosts or credentials.

A ten-second request budget includes authentication (up to three seconds) and
upstream requests. Transient network errors and GET 502/503/504 responses can
be retried once within the budget. HTTP 429 is not retried. Validated data may
be cached in memory for up to five minutes (availability: one minute), subject
to provider headers; `no-store`, `no-cache`, and `private` disable caching.
Original provider timestamps are retained. AERIVA planning warning availability
is distinct from an empty warning list.

Per-process admission limits are 120 authentication attempts, 25 authenticated
requests total, and 15 per user per rolling minute. Each partner has a separate
50-attempt rolling-minute budget including retries. These limits deliberately
leave headroom below the documented partner quota of 60 requests/minute/key.
Use one worker and one active integration instance until rate limiting is shared
across replicas. Apply HTTPS and gateway ingress limits before public exposure;
no partner credentials, user tokens, or private `.env` values belong in Expo or
logs. The integration is read-only, and CourtSlot availability is not a booking
confirmation. No environmental result automatically reschedules an event.

## Verification

```powershell
python -m pytest integration/tests -q
```

Tests use controlled HTTP responses for the provider contracts, credential
separation, access checks, retry, timeouts, caching, and degraded responses.
They do not prove live partner authorization or forecast availability. Verify
both services with authorized keys before claiming end-to-end integration.

See [partner contracts](../docs/integrations/consuming-partner-apis.md) and
[README.txt](README.txt) for additional documentation.
