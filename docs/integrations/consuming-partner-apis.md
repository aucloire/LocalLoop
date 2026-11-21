# Consuming Aeriva and CourtSlot from LocalLoop

LocalLoop publishes a documented read-only event catalog to partners, but
**consuming their services requires an implemented API and credentials**. The
AERIVA HTTP adapter is prepared in a separate integration service against the
AERIVA Integration Contract v1.0.0 (2026-11-22) and tested using mocked
responses only. Its live forecasts and CourtSlot availability are **not yet
verified**. Do not claim an end-to-end live integration before the partner
services are deployed and successfully tested.

## AERIVA assessment and time-window advice

The agreed integration contract describes target URLs
`https://aeriva.stei.site/api/v1/environment/assessment` and
`/api/v1/environment/recommendations`, each requiring the caller's AERIVA-
issued `X-API-Key` and `lat`, `lon`, `start`, `end` (ISO 8601 with offset,
start inclusive, end exclusive). AERIVA's target schema defines:

- Assessment: `data_status` (`available`, `partial`, `unavailable`), per-period
  `assessment_status` (`available`, `insufficient_data`), caution levels
  (`good`, `moderate`, `caution`, `high_caution`) only when valid, and nullable
  indicators with source, units and freshness.
- Recommendations: `status` (`available` or `insufficient_data`) and optional
  `recommended_period` with explanation `reasons`.
- HTTP error body: `{"error":{"code":"...","message":"..."}}`; HTTP 422
  `OUT_OF_FORECAST_RANGE` is distinct from HTTP 503 `SOURCE_UNAVAILABLE`.
- Shared target usage: 60 requests/minute/key/service (not yet proven enforced),
  10-second integrator request budget, at most one retry of transient GET
  errors, maximum five-minute cache with shorter provider expiry honored.

The adapter models these values but cannot verify real forecasts, actual
freshness, operational quota, or key authorization until AERIVA is deployed.
The AERIVA key for **outbound** calls is not LocalLoop's key for allowing AERIVA
**inbound** catalog access.

## CourtSlot service contract status

AERIVA v1.0.0 proposes a facilities collection, individual facility details,
and facility availability response, but the CourtSlot team has not independently
confirmed that these endpoints are implemented. Do not treat the URLs from
AERIVA as a published CourtSlot service contract.

### CourtSlot information still needed

- Public service **base URL**, facility catalog and slot availability endpoints,
  method, authentication and any rate limits.
- Facility IDs, sport/activity types, city/location search, timezone handling,
  available slot fields and duration semantics.
- Response sample and error conventions, and any restrictions on cached
  availability data.
- Confirmation whether an available slot is only advisory (it is **not** a
  completed reservation unless CourtSlot explicitly confirms otherwise).

## LocalLoop integration behavior

Only minimal event context should leave LocalLoop: published event metadata,
schedule and location. Never send JWTs, user email addresses, registration
records, interest answers, partner catalog API keys, or other PII.

Adapters should enforce bounded timeouts, validate upstream response formats,
cache eligible results briefly with a clear freshness timestamp, and return
an explicit unavailable/unsupported state rather than breaking event creation
or participation. The AERIVA endpoints, security header and response mappings are implemented
with test doubles in `integration/`. The CourtSlot adapter will be implemented
only after receiving CourtSlot's independently confirmed contract.
External services must not be deployed on the shared STB as new consumers.
