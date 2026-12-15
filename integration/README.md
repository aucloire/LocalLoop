# LocalLoop contextual planning service

A standalone FastAPI service combining LocalLoop event context with CourtSlot facility discovery and availability, AERIVA environmental advice, and optional Geoapify venue lookup. It has no database, does not book facilities, and does not change events or registrations. The [deployment guide](../infra/README.md) describes the current container topology; the service can also run independently on a permitted host.

## Configuration and local development

| Environment variable | Purpose |
| --- | --- |
| `LOCALLOOP_API_BASE_URL` | Core base URL; production `https://localloop.stei.fun`, local `http://127.0.0.1:8765` |
| `AERIVA_BASE_URL` | `https://apayapapaya.stei.site` |
| `LOCALLOOP_AERIVA_API_KEY` | Outbound key issued by AERIVA |
| `COURTSLOT_BASE_URL` | `https://courtslot.stei.fun` |
| `LOCALLOOP_COURTSLOT_API_KEY` | Outbound key issued by CourtSlot |
| `LOCALLOOP_GEOAPIFY_API_KEY` | Optional Geoapify key |

The Core variables `LOCALLOOP_PARTNER_*_API_KEY` are distinct inbound credentials. Do not reuse them as outbound keys. `.env` is not automatically loaded by the Python process. Public upstreams must use HTTPS; loopback HTTP is permitted for development, and Compose uses the explicitly permitted `http://core:8765` for Core.

Start Core first ([setup](../backend/README.md)). From the repository root with an activated Python virtual environment:

```powershell
python -m pip install -e './integration[dev]'
$env:LOCALLOOP_API_BASE_URL = 'http://127.0.0.1:8765'
$env:AERIVA_BASE_URL = 'https://apayapapaya.stei.site'
$env:COURTSLOT_BASE_URL = 'https://courtslot.stei.fun'
$env:LOCALLOOP_AERIVA_API_KEY = [System.Net.NetworkCredential]::new('', (Read-Host 'AERIVA API key' -AsSecureString)).Password
$env:LOCALLOOP_COURTSLOT_API_KEY = [System.Net.NetworkCredential]::new('', (Read-Host 'CourtSlot API key' -AsSecureString)).Password
python -m uvicorn localloop_context.main:app --host 127.0.0.1 --port 8780
```

Supply the optional geocoding key the same way when needed. Missing keys produce explicit unavailable results. For local Docker use, see [infra](../infra/README.md#local-verification).

## LocalLoop-facing API

Production gateway: `https://localloop.stei.fun`. Local standalone Swagger: `http://127.0.0.1:8780/docs`. The public gateway routes `/api/context/` to this service; its root `/docs` describes Core, not integration.

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/context/health` | Service health, not provider health |
| GET | `/api/context/facilities` | Catalog; `city`, `type`, `lat`, `lon`, `radius_km`, `limit`, `cursor` |
| GET | `/api/context/facilities/{facility_id}` | Facility detail |
| GET | `/api/context/facilities/{facility_id}/availability` | Aggregate slots; requires `start`, `end` |
| GET | `/api/context/planning/environment/{kind}` | Organizer preview; requires `lat`, `lon`, `start`, `end` |
| GET | `/api/context/events/{event_id}/{kind}` | Context for a published event |
| POST | `/api/context/planning/geocode` | Organizer address lookup; body `{"query":"Jalan Ganesha, Bandung"}` |

Data routes require a valid LocalLoop bearer JWT; planning routes require the organizer role. `kind` is `assessment`, `recommendations`, or `planning-data`. Time windows use ISO 8601 offsets and are half-open (`[start,end)`). Event context skips online or indoor events and missing schedules or coordinates. Unknown venue types are not assumed to be indoor or outdoor.

Successful and degraded provider responses contain `status`, `source`, `cached`, `data`, and optional `reason` and `retry_after_seconds`; event context also includes `event_id`. HTTP error responses may use a different shape. Statuses:

| Status | Meaning |
| --- | --- |
| `available` | Requested data is available; not a guarantee of safe conditions or a free venue |
| `insufficient_data` | Not enough usable data, including an unsupported forecast window |
| `not_applicable` | The event does not require or cannot use this advisory |
| `unavailable` | Provider or service cannot supply the information |

Empty lists are valid results. Partial environmental results retain null indicators. Unknown events/facilities return 404, invalid input returns 400/422, authentication failure returns 401, and disallowed roles return 403. Integration admission limits return 429 with `Retry-After`; unavailable or invalid Core authentication responses return 503. Provider-level failures can instead produce a degraded advisory with HTTP 200, so clients must inspect its `status` and `reason` rather than interpreting HTTP success as provider success.

Example authenticated request from PowerShell (set `$token` privately to a valid organizer access token):

```powershell
$base = 'https://localloop.stei.fun'
$headers = @{ Authorization = "Bearer $token" }
Invoke-RestMethod "$base/api/context/facilities?city=Bandung&limit=10" -Headers $headers
Invoke-RestMethod "$base/api/context/planning/geocode" -Method Post -Headers $headers -ContentType 'application/json' -Body (@{query='Jalan Ganesha, Bandung'} | ConvertTo-Json)
```

Use a real returned facility ID and a future ISO 8601 range to request availability. For environmental preview, use a confirmed coordinate pair and a supported future window. Do not log tokens or keys.

## Outbound partner contracts

### CourtSlot

Base URL: `https://courtslot.stei.fun`. Authentication: provider-issued `X-API-Key`.

| GET endpoint | Purpose |
| --- | --- |
| `/api/public/facilities` | Search and cursor pagination |
| `/api/public/facilities/{facility_id}` | Facility detail |
| `/api/public/facilities/{facility_id}/availability` | Availability by unit and time range |

City and type are exact case-insensitive filters. Geographic filtering uses paired WGS84 `lat`/`lon`; radius requires both. Default page size is 20, maximum 100; retain filters when using `next_cursor`. Closed facilities may appear. Missing coordinates and detail URLs may be null. LocalLoop facility path IDs must match `^[A-Za-z0-9_-][A-Za-z0-9_.-]*$` (1–128 characters).

Availability accepts zoned ISO 8601 `start`/`end`, a positive interval of at most 31 days, and returns complete 60-minute slots within the range. Slot status is `available`, `full`, or `closed`; `remaining_capacity` may be null. Do not infer availability for missing intervals or equate facility capacity with event capacity. A facility association is a reference, not a booking.

References: [API catalog](https://github.com/keisharyaa/18224009_18224063_CourtSlot/blob/main/docs/CourtSlot_API_Catalog.json), [contract decisions](https://github.com/keisharyaa/18224009_18224063_CourtSlot/blob/main/docs/contract-decisions.md), [provider implementation](https://github.com/keisharyaa/18224009_18224063_CourtSlot/blob/main/backend/app/public.py).

### AERIVA

Base URL: `https://apayapapaya.stei.site`. Authentication: provider-issued `X-API-Key`.

| GET endpoint | Purpose |
| --- | --- |
| `/api/v1/environment/assessment` | Caution levels and indicator readings |
| `/api/v1/environment/recommendations` | Relatively preferable period, when at least two complete periods can be compared |
| `/api/v1/environment/planning-data` | Hourly readings, planning levels and separate BMKG warning status |

All require `lat`, `lon`, `start`, `end`. The forecast horizon extends from the current UTC hour through the end of the fifth UTC calendar day including today, with requests spanning at most five days within that horizon. Out-of-range HTTP 422 is handled separately from a provider outage.

Data status is `available`, `partial`, or `unavailable`. Caution levels are `good`, `moderate`, `caution`, `high_caution`; LocalLoop does not recreate the scoring algorithm. Indicators include US AQI, apparent temperature, rain probability and UV index. Null readings are not zero. Official warning availability is distinct from an empty warning list. These results are informational, not safety guarantees, and never automatically reschedule an event.

References: [AERIVA repository](https://github.com/AthallaAnanda/AERIVA), [provider OpenAPI](https://apayapapaya.stei.site/openapi.json).

### Optional venue geocoding

Geoapify resolves organizer-submitted venue queries. The `query` is 3–240 characters, whitespace is normalized, and control characters remaining after normalization are rejected. The provider request asks for at most five results. Results contain `data.items` (label, `lat`, `lon`, result type, confidence) and `data.attribution`. The adapter returns Indonesian OpenStreetMap amenity, building and street matches; city/region centroids are not substituted. A street match is approximate. The organizer explicitly confirms a match; an unresolved address does not block publication. Changing a selected address invalidates old coordinates.

Create a key via [Geoapify](https://myprojects.geoapify.com/) and consult [provider pricing and limits](https://www.geoapify.com/pricing/). The adapter limits attempts per process to 2,000 per rolling 24 hours and four per second, with one request per submitted search, no automatic retry and no server-side search cache. Counters reset on restart. Missing credentials or quota exhaustion returns an unavailable result. Display returned Geoapify and OpenStreetMap attribution with the results and reused geocoded location. Only the venue query is sent, never the user JWT. Avoid private addresses and upstream URL logging (the key is a query parameter).

## Reliability and security

JWTs are validated through Core `/api/auth/me`; published event metadata is read from `/api/events/{event_id}`. Upstream requests use only the necessary location/time/filter data and the provider's own key. Clients cannot supply arbitrary upstream hosts or keys.

- Ten-second request budget includes authentication (up to three seconds); at most one retry for transient GET network faults and 502/503/504.
- HTTP 429 is not automatically retried; numeric `Retry-After` is retained.
- Validated provider responses may be cached internally for up to five minutes (availability: one minute), subject to provider directives. `no-store`, `no-cache` and `private` disable caching; AERIVA's documented `no-store` must be honored. The integration service itself sets `Cache-Control: no-store` on HTTP responses; this is separate from its internal provider-result cache.
- Per-process admission limits: 120 authentication attempts, 25 authenticated requests total, 15 per user per rolling minute. Separate provider budgets are 50 attempts per rolling minute, including retries, below the shared 60-request target.
- Use one worker/active instance unless rate limiting becomes shared. Protect ingress with HTTPS and gateway limits. Keep all credentials on the server.

## Verification

```powershell
python -m pytest integration/tests -q
```

Contract tests use controlled provider responses and cover auth, credential isolation, validation, rate limits, retries, caching and degraded results. Live verification requires assigned keys and reachable upstreams. A health check or a successful fallback response alone is not proof that a provider returned live data.

For inbound partner access to LocalLoop, see [partner catalog](../docs/integrations/partner-catalog.md).
