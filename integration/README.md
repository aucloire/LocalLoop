# LocalLoop contextual event advisory service

This is a **separate integration service** that combines published LocalLoop
metadata with AERIVA environmental assessments. Do **not** deploy it in the
shared STB; the STB hosts the LocalLoop core API only. Keep AERIVA credentials
outside Expo, Git, logs and screenshots.

## Configuration

The environment variables are:

| Variable | Meaning |
| --- | --- |
| `LOCALLOOP_API_BASE_URL` | LocalLoop public HTTPS base URL; default `https://localloop.stei.fun` |
| `AERIVA_BASE_URL` | AERIVA HTTPS base URL; default `https://aeriva.stei.site` |
| `LOCALLOOP_AERIVA_API_KEY` | **Outbound** service key issued to LocalLoop by AERIVA; left unset until received |

The inbound key `LOCALLOOP_PARTNER_AERIVA_API_KEY` authenticates AERIVA against
LocalLoop; it is **not** used here. A `.env` file is not automatically loaded.
For local development, the base URLs may use `http://localhost` or
`http://127.0.0.1`; production upstream URLs must use HTTPS.

From the repository root:

```powershell
.\backend\.venv\Scripts\python.exe -m pip install -e './integration[dev]'
$env:LOCALLOOP_API_BASE_URL = 'http://127.0.0.1:8765'
$env:AERIVA_BASE_URL = 'https://aeriva.stei.site'
# Set LOCALLOOP_AERIVA_API_KEY only when AERIVA issues the actual key.
.\backend\.venv\Scripts\python.exe -m uvicorn localloop_context.main:app --app-dir integration --host 127.0.0.1 --port 8780
```

## Public read-only routes

- `GET /api/context/events/{event_id}/assessment`
- `GET /api/context/events/{event_id}/recommendations`
- `GET /api/context/health`

A published LocalLoop event is fetched from `GET /api/events/{event_id}`;
LocalLoop event requests never send user JWTs or any registration data. The
AERIVA request uses `GET /api/v1/environment/assessment` or
`GET /api/v1/environment/recommendations` with `lat`, `lon`, `start`, and `end`
and the separately configured outbound `X-API-Key`.

Advisory responses have `status` (`available`, `insufficient_data`,
`not_applicable`, or `unavailable`), `reason` for fallback states, `event_id`,
`source`, `cached`, and `data` (validated AERIVA response or `null`).
Absent coordinates, online/indoor events and missing schedule result in
`not_applicable`; an unset AERIVA key, outage, invalid upstream schema, or rate
limit results in `unavailable`. Forecast-window rejection results in
`insufficient_data`. A missing/unpublished LocalLoop event returns HTTP 404.
Validated AERIVA responses are cached in memory for **at most five minutes**,
shortened by upstream `Cache-Control` or `Expires` when present. The original
`generated_at` stays visible, and cached data is marked as such. Missing-data
responses never become positive safety assessments. The AERIVA contract's
proposed limit of 60 requests/minute is **not evidence** that their deployed
service already enforces that quota or that arbitrary future dates have
forecasts.

Requests for both LocalLoop event context and AERIVA share a **ten-second
total budget**. Transient GET network failures and HTTP 502/503/504 are retried
at most once within the budget. HTTP 429 is not retried; an integer
`Retry-After` value is returned to the client with the fallback response,
without waiting beyond the request budget. No partner calls are made
if the outbound AERIVA key has not been configured.

## Operational limitations

The integration endpoint is deliberately read-only, but calling it consumes
LocalLoop and AERIVA request quotas. **Do not expose it to the public Internet
without authenticated access or effective gateway-level controls**. Those controls are
not yet implemented in this demonstration adapter. In particular, never put
AERIVA's service key in a distributed Expo application as a workaround.


The source API paths and response structure are based on the AERIVA design
provided by the partner team. **Their core service is not deployed yet**, so
these adapters have only been exercised with mocked network responses. The
configured HTTPS domains are intended hostnames, not evidence of availability.
We must verify live authentication, actual forecasts, response variants and
end-to-end app behavior when their service becomes available.

This adapter does not book CourtSlot facilities or automatically cancel events.
CourtSlot's contract remains pending. No integrated service should be deployed
on the shared STB.
