# Consuming Aeriva and CourtSlot from LocalLoop

LocalLoop publishes a documented read-only event catalog to partners, but
**consuming their services requires their actual API specifications**. The
external HTTP adapters are **not implemented** in the notification code. Do not
claim that Aeriva forecasts or CourtSlot availability are live until an actual
request/response contract and end-to-end test exist.

## Aeriva information needed

- Public service **base URL** and exact advisory/forecast endpoint, HTTP method,
  authentication and any rate limits.
- Required parameters: coordinates or a place identifier, forecast date/time,
  units and timezone conventions; forecast horizon.
- Response sample and definitions of advisory values, freshness and error codes.
- Whether date/time alternatives are offered, and how forecast-unavailable
  dates should be distinguished from a service outage.

## CourtSlot information needed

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
or participation. Specific endpoints, authentication headers and response
mappings will be implemented **from the received partner documentation**.
External services must not be deployed on the shared STB as new consumers.
