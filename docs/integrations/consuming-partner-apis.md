# Consuming Aeriva and CourtSlot from LocalLoop

The standalone integration service is a read-only adapter between LocalLoop's
mobile client and both partner APIs. Its implementation is based on AERIVA Core
API v1.0.0 and CourtSlot's implemented partner catalog. Live partner credential
and data verification is separate from the automated contract tests.

## AERIVA

Base URL: `https://apayapapaya.stei.site`.
Authentication: `X-API-Key` issued to LocalLoop by AERIVA.

| GET endpoint | Purpose |
| --- | --- |
| `/api/v1/environment/assessment` | Environmental caution and indicator readings |
| `/api/v1/environment/recommendations` | Relatively preferable period, when at least two complete periods can be compared |
| `/api/v1/environment/planning-data` | Hourly readings, planning levels and separate BMKG warning status |

All three require `lat`, `lon`, `start`, and `end`. Use WGS84 coordinates and
ISO 8601 timestamps with offsets; the window is `[start,end)`. The forecast
horizon runs from the current UTC hour to the end of the fifth UTC calendar day,
including today. Each request can span at most five days within that horizon.
An HTTP 422 out-of-range response is distinct from an unavailable source.

Assessment data has `available`, `partial`, or `unavailable` status. Caution
levels (`good`, `moderate`, `caution`, `high_caution`) are provider results, not
medical or safety guarantees. AERIVA assesses `us_aqi`, `apparent_temperature`,
`precipitation_probability`, and `uv_index`. Planning data also contains
additional indicators and official warnings. Null readings are not interpreted
as zero. LocalLoop does not recreate AERIVA's scoring algorithm.

References: [AERIVA README](https://github.com/AthallaAnanda/AERIVA/blob/main/README.md),
[deployed OpenAPI](https://apayapapaya.stei.site/openapi.json).

## CourtSlot

Base URL: `https://courtslot.stei.fun`.
Authentication: `X-API-Key` issued to LocalLoop by CourtSlot.

| GET endpoint | Purpose |
| --- | --- |
| `/api/public/facilities` | Facility search and cursor pagination |
| `/api/public/facilities/{facility_id}` | Single facility |
| `/api/public/facilities/{facility_id}/availability` | Aggregate availability by unit and interval |

`city` and `type` are exact case-insensitive filters. Geographic filtering
requires paired `lat` and `lon`; `radius_km` requires both. The default page size
is 20, maximum 100; use `next_cursor` with the same filters. Missing facility
coordinates and detail URLs may be null. Closed facilities can appear in results.
The integration accepts the provider's alphanumeric, underscore, hyphen and dot
facility IDs as path segments (maximum 128 characters).

Availability uses zoned ISO 8601 `start` and `end`, a positive interval of at
most 31 days, and returns only complete 60-minute slots inside the window. Slots
have `available`, `full`, or `closed` status with nullable nonnegative
`remaining_capacity`. Do not infer availability in missing time intervals or
equate remaining facility capacity with event participant capacity. An available
slot is neither a booking nor a reservation guarantee.

References: [CourtSlot API catalog](https://github.com/keisharyaa/18224009_18224063_CourtSlot/blob/main/docs/CourtSlot_API_Catalog.json),
[contract decisions](https://github.com/keisharyaa/18224009_18224063_CourtSlot/blob/main/docs/contract-decisions.md),
[partner implementation](https://github.com/keisharyaa/18224009_18224063_CourtSlot/blob/main/backend/app/public.py).

## LocalLoop behavior

The integration validates LocalLoop JWTs through Core and never forwards them
to partners. It sends only coordinates, time ranges, facility identifiers and
catalog filters needed for the request. Partner keys remain server-side and are
distinct from the incoming catalog keys issued by LocalLoop.

Both providers document 60 requests/minute/key. The adapter enforces a bounded
ten-second request budget and at most one retry for transient GET failures. It
never retries HTTP 429 automatically; numeric `Retry-After` is preserved. It
validates and caches eligible responses for up to five minutes (availability:
one minute), subject to provider cache directives. AERIVA currently sends
`Cache-Control: no-store`, so its responses must not be cached. The application
retains original freshness timestamps and distinguishes empty, insufficient,
not-applicable and unavailable results.

See [integration service documentation](../../integration/README.md) for the
LocalLoop-facing endpoints, access controls, configuration and tests. The
integration does not perform partner reservations or automatically change an
event. Deployment requires a permitted host, HTTPS, and gateway ingress limits.

## Optional address resolution

For venues not listed in CourtSlot, the organizer may explicitly search for a
location using the integration service's `POST /api/context/planning/geocode`
route. The optional Geoapify utility resolves candidate coordinates; it is not
a substitute for either group API. The organizer must confirm the match before
requesting AERIVA advice or storing the coordinates. An unresolved address does
not block publication. The integration service handles the Geoapify key, quota,
response validation and provider attribution. See [integration documentation](../../integration/README.md#optional-venue-geocoding).
