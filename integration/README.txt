LocalLoop contextual planning service

This standalone FastAPI service reads LocalLoop event context and consumes
CourtSlot facility/availability data and AERIVA environmental advisories.
It does not create reservations, change registrations, or maintain a database.
The service can run locally or in a separate STB container under the course
staff approval reported by the team. See ../infra/README.md.

Configuration (private server environment)
  LOCALLOOP_API_BASE_URL=https://localloop.stei.fun
  AERIVA_BASE_URL=https://apayapapaya.stei.site
  LOCALLOOP_AERIVA_API_KEY=<issued by AERIVA>
  COURTSLOT_BASE_URL=https://courtslot.stei.fun
  LOCALLOOP_COURTSLOT_API_KEY=<issued by CourtSlot>
  LOCALLOOP_GEOAPIFY_API_KEY=<optional free Geoapify key>

Install from the repository root in an activated Python environment:
  python -m pip install -e './integration[dev]'
  python -m uvicorn localloop_context.main:app --host 127.0.0.1 --port 8780

Set the environment variables before launch; .env is not loaded automatically.
For a local Core, use http://127.0.0.1:8765 as LOCALLOOP_API_BASE_URL.
Swagger UI: http://127.0.0.1:8780/docs

GET endpoints:
  /api/context/health
  /api/context/facilities
  /api/context/facilities/{facility_id}
  /api/context/facilities/{facility_id}/availability
  /api/context/planning/environment/{kind}
  /api/context/events/{event_id}/{kind}

POST /api/context/planning/geocode: optional organizer address lookup;
body {"query":"venue address"}. Returns candidate coordinates and attribution.
No match or unavailable data does not prevent event creation. See README.md
for quota and attribution requirements.

Environment kind: assessment, recommendations, planning-data.
Data routes require a LocalLoop Bearer access token. Organizer access is
required for planning previews. Tokens are validated only against LocalLoop
Core; partner credentials remain on the integration host.

Availability is an advisory snapshot, never a reservation confirmation.
Missing or partial environmental data is not a safety guarantee. The service
uses a ten-second request budget, bounded retries, provider-aware caching,
per-user and per-provider request limits, and explicit degraded states.
Use one active worker, and an HTTPS gateway with ingress limits for deployment.

Tests: python -m pytest integration/tests -q
The tests use mock HTTP responses. Live authorization and end-to-end partner
integration must be verified separately with the assigned keys.
See README.md and ../docs/integrations/consuming-partner-apis.md.
