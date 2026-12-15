# Testing and evaluation

This guide describes how to reproduce LocalLoop's automated tests, validate its mobile flows and external integrations, and assess its deployed services. It preserves the 9 December historical baseline and subsequent regression records. Examples and acceptance criteria are not measurements.

## Final verification summary

As of 15 December 2026, the audited merged revision is [`9e852592842ae3cf153cbd23e4d2c0bcfef0fc0c`](https://github.com/aucloire/LocalLoop/commit/9e852592842ae3cf153cbd23e4d2c0bcfef0fc0c). The latest CI records show 488 passing Python tests on each of Python 3.11 and 3.12, and 92 passing frontend Node tests (580 cases across the two suites, without counting the Python version matrix twice). The final mobile dependency configuration uses Expo SDK 58, React Native 0.88.2 and React 19.3.0.

- [Final automated verification](#final-automated-verification--15-december-2026): backend, mobile and container release checks passed.
- [Android release regression](#android-release-regression--15-december-2026): corrected standalone APK; all ten acceptance scenarios were reported successful by the operator, not independently repeated by the documentation author.
- Physical-device seat-offer acceptance, external partner-origin catalog requests, isolated restore rehearsal and poster delivery timing remain unverified. The submission mirror is not yet recorded.

The original Expo Go baseline, failed initial APK and public-access probes are retained for traceability. CI success does not establish live STB deployment or external provider availability.

- [Core development](../../backend/)
- [Mobile development](../../frontend/)
- [Integration service](../../integration/README.md)
- [Deployment and recovery](../../infra/README.md)
- [Core API specification](../api/openapi.yaml)

## 1. Test environment and evidence policy

| Component | Verified baseline / configuration |
| --- | --- |
| Source revision | [`c017196eddae4f53c179d763f3c92fa664ef6299`](https://github.com/aucloire/LocalLoop/commit/c017196eddae4f53c179d763f3c92fa664ef6299), 2026-12-09 |
| Automated backend | GitHub-hosted Ubuntu, Python 3.11 and 3.12, pytest, FastAPI TestClient and controlled HTTP responses |
| Automated mobile | GitHub-hosted Ubuntu, Node.js 22, TypeScript, Node test runner, Expo dependency check |
| Mobile stack | Expo SDK 58, React Native 0.88.1, React 19.3.0, Expo Router; Android package `fun.stei.localloop` |
| Deployment design | ARM64 STB; single-worker Core and integration containers, Nginx gateway, persistent SQLite and WebP media |
| Schema | Version 10, verified in CI |
| Public service address | `https://localloop.stei.fun` |
| Physical Android device / OS / Expo Go version | Xiaomi 13T / Android 16 / Expo Go 58.0.5 (operator-reported, 2026-12-09) |
| Mobile testing network | Wi-Fi (operator-reported) |
| Standalone Android APK | Not assessed in this baseline |

Use an isolated local database or authorized fictional test accounts and disposable events. Do not run destructive tests against the shared deployment, cancel genuine registrations, change production credentials, stop partner services or exhaust quotas. Obtain the operator's approval before any production write. Use future dates relative to the execution date, not hard-coded historical dates. A full event, waitlist offer or ended event may require an intentionally prepared fixture; do not alter server clocks to manufacture a result.

**Status vocabulary:** `PASS` (observed outcome matches criterion, with traceable evidence), `FAIL` (observed mismatch), `BLOCKED` (prerequisite or provider unavailable), `NOT RUN` (no case-level evidence recorded), `N/A` (not applicable, explain why). `REPORTED` denotes a broad operator confirmation without a retained case-level record, and is not counted as a verified pass.

Record commit, timestamp with timezone, device/OS, app mode (Expo Go or APK), API origin, actor, input, actual outcome, status and evidence reference for each manual execution. Preserve failed runs and document fixes/retests instead of overwriting history. Do not publish secrets, tokens, session dumps, real participant information or raw provider credentials. Store reviewed, non-sensitive screenshots and sanitized logs under [`evidence/`](evidence/); keep unredacted originals in the private team evidence folder. Screenshots show visible states, not all underlying assertions. GitHub Actions logs may expire, so retain a sanitized summary for long-term reproducibility.

## 2. Verified automated baseline

The following results were read from the completed GitHub Actions job logs for the revision above on 9 December 2026. Durations are test-runner execution times on CI, not API response latency or application performance.

| Check | Result | Duration | Evidence |
| --- | --- | --- | --- |
| Backend + integration, Python 3.11 | 488 passed, 1 warning | 47.69 s | [Job log](https://github.com/aucloire/LocalLoop/actions/runs/48287326217/job/148245397445) |
| Backend + integration, Python 3.12 | 488 passed, 1 warning | 65.13 s | [Job log](https://github.com/aucloire/LocalLoop/actions/runs/48287326217/job/148245397937) |
| Frontend Node tests | 81 passed, 0 failed, 0 cancelled, 0 skipped, 0 todo | 829.9381 ms | [Job log](https://github.com/aucloire/LocalLoop/actions/runs/48287326279/job/148245397912) |
| TypeScript type-check | PASS | — | [Expo checks](https://github.com/aucloire/LocalLoop/actions/runs/48287326279) |
| Expo dependency compatibility | PASS | — | [Expo checks](https://github.com/aucloire/LocalLoop/actions/runs/48287326279) |
| Temporary SQLite migration, readiness check, repeat migration | PASS on both Python versions; schema 10 | — | [Backend CI](https://github.com/aucloire/LocalLoop/actions/runs/48287326217) |
| AMD64/ARM64 image builds and isolated gateway smoke check | PASS; both health endpoints returned `{"status":"ok"}`; schema 10 | — | [Container release](https://github.com/aucloire/LocalLoop/actions/runs/48287326368), [publish job](https://github.com/aucloire/LocalLoop/actions/runs/48287326368/job/148246635900) |

**Interpretation:** 569 executed cases across the combined Python suite (488) and mobile suite (81), all passing in the recorded runs. Python 3.11 and 3.12 execute the same suite; do not add them together as unique cases. Parametrized cases are included in the runner totals. The Python 3.11 log identifies a `StarletteDeprecationWarning` from `fastapi.testclient` concerning `httpx` with `starlette.testclient`; investigate dependency compatibility separately. There is no measured line/branch coverage percentage in this baseline. Mocked integration responses, source assertions and isolated CI smoke checks do not establish actual provider availability, device usability or production uptime.

### Final automated verification — 15 December 2026

The following results were retrieved from completed GitHub Actions jobs for merged revision [`9e852592842ae3cf153cbd23e4d2c0bcfef0fc0c`](https://github.com/aucloire/LocalLoop/commit/9e852592842ae3cf153cbd23e4d2c0bcfef0fc0c) (PR #43). The historical 9 December results above remain unchanged.

| Check | Result | Duration | Evidence |
| --- | --- | --- | --- |
| Backend + integration, Python 3.11 | 488 passed, 1 warning | 71.75 s | [Job log](https://github.com/aucloire/LocalLoop/actions/runs/49537812188/job/152518677534) |
| Backend + integration, Python 3.12 | 488 passed, 1 warning | 66.32 s | [Job log](https://github.com/aucloire/LocalLoop/actions/runs/49537812188/job/152518677008) |
| Frontend Node tests | 92 passed, 0 failed, 0 skipped | 559.64972 ms | [Job log](https://github.com/aucloire/LocalLoop/actions/runs/49537812340/job/152518679278) |
| TypeScript type-check and Expo dependency compatibility | PASS | — | [Expo checks](https://github.com/aucloire/LocalLoop/actions/runs/49537812340) |
| SQLite migration, readiness and repeat migration | PASS; schema 10 | — | [Backend CI](https://github.com/aucloire/LocalLoop/actions/runs/49537812188) |
| Container builds and isolated gateway smoke check | PASS; both health endpoints OK; schema 10 | — | [Container release](https://github.com/aucloire/LocalLoop/actions/runs/49537812283), [publish job](https://github.com/aucloire/LocalLoop/actions/runs/49537812283/job/152520264912) |

The final total is 580 executed cases across the Python and mobile suites, 11 more than the historical baseline. These are runner counts, not line/branch coverage or a device pass rate. The successful [container release](https://github.com/aucloire/LocalLoop/releases/tag/deploy-9e852592842ae3cf153cbd23e4d2c0bcfef0fc0c) does not independently confirm installation on the STB.

### Reproduce automated tests

From the repository root in PowerShell (Python 3.11/3.12 and Node.js 22 installed):

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e './backend[dev]' -e './integration[dev]'
python -m pytest backend/tests integration/tests -q
```

For separate suite totals and test inventories:

```powershell
python -m pytest backend/tests -q
python -m pytest integration/tests -q
python -m pytest backend/tests integration/tests --collect-only -q
```

These commands produce fresh results; they are not assumed to reproduce the exact historical timing or count on a newer revision. To check schema migration and demo seeding without touching a live database:

```powershell
$TestDir = Join-Path $env:TEMP "localloop-test-$([guid]::NewGuid())"
New-Item -ItemType Directory -Path $TestDir | Out-Null
$TestDb = Join-Path $TestDir 'localloop.sqlite3'
python -m app.cli.migrate --database "$TestDb"
python -m app.cli.migrate --database "$TestDb" --check
python -m app.cli.migrate --database "$TestDb"
# Ensure poster output stays inside the temporary directory.
$OldMedia = $env:LOCALLOOP_MEDIA_DIR
try {
    $env:LOCALLOOP_MEDIA_DIR = Join-Path $TestDir 'event-posters'
    python -m app.cli.seed_demo --database "$TestDb" --dry-run
    python -m app.cli.seed_demo --database "$TestDb" --apply
    (Get-ChildItem "$env:LOCALLOOP_MEDIA_DIR\*.webp").Count
    python -m app.cli.seed_demo --database "$TestDb" --dry-run
} finally {
    $env:LOCALLOOP_MEDIA_DIR = $OldMedia
}
```

Expected for a fresh database: 40 events, 8 organizers, 40 participants, 40 posters; the final invocation returns `already_seeded`. Use different test-only passwords when prompted. Check exit codes, count and integrity; do not copy the temporary database into production. The seeder does not update previously seeded records. Participation totals vary with the seeding date.

Mobile tests (from root):

```powershell
cd frontend
npm ci
npm run typecheck
npm test
npm run expo:check
npx expo-doctor
```

`expo-doctor` is an additional local check, not a recorded CI pass above. For mobile runtime testing, configure both `EXPO_PUBLIC_API_URL` and `EXPO_PUBLIC_INTEGRATION_API_URL` in `frontend/.env` and run `npx expo start --clear`. Never place server secrets in `EXPO_PUBLIC_*` variables. See the mobile guide for installation and connectivity.

### Coverage map by test source

The inventory at the baseline contains 31 backend test files, 3 integration test files and 13 frontend test files. These links identify suites to inspect for detailed assertions; this is feature coverage, not a measured code-coverage report.

| Area | Representative source files |
| --- | --- |
| Authentication, account rules and abuse limits | [`test_account_authentication.py`](../../backend/tests/test_account_authentication.py), [`test_authentication.py`](../../backend/tests/test_authentication.py), [`test_auth_rate_limits.py`](../../backend/tests/test_auth_rate_limits.py), [`auth-contract.test.mjs`](../../frontend/tests/auth-contract.test.mjs) |
| Event catalog, lifecycle and ownership | [`test_event_catalog_api.py`](../../backend/tests/test_event_catalog_api.py), [`test_event_management.py`](../../backend/tests/test_event_management.py), [`test_organizer_api.py`](../../backend/tests/test_organizer_api.py), [`test_published_event_edits.py`](../../backend/tests/test_published_event_edits.py) |
| Registrations, capacity and cancellation | [`test_participation_api.py`](../../backend/tests/test_participation_api.py), [`test_registration_service.py`](../../backend/tests/test_registration_service.py), [`test_waitlist_admission.py`](../../backend/tests/test_waitlist_admission.py), [`test_registration_cancellation.py`](../../backend/tests/test_registration_cancellation.py) |
| Reconfirmation, offers and check-ins | [`test_reconfirmations.py`](../../backend/tests/test_reconfirmations.py), [`test_reconfirmation_offer_api.py`](../../backend/tests/test_reconfirmation_offer_api.py), [`test_waitlist_offers.py`](../../backend/tests/test_waitlist_offers.py), [`test_waitlist_offer_discovery_api.py`](../../backend/tests/test_waitlist_offer_discovery_api.py), [`test_checkins.py`](../../backend/tests/test_checkins.py) |
| Audience consent and aggregate privacy | [`test_audience_insights_api.py`](../../backend/tests/test_audience_insights_api.py), [`participant-flow.test.mjs`](../../frontend/tests/participant-flow.test.mjs), [`organizer-event-form.test.mjs`](../../frontend/tests/organizer-event-form.test.mjs) |
| Notifications and media | [`test_notifications_api.py`](../../backend/tests/test_notifications_api.py), [`test_posters.py`](../../backend/tests/test_posters.py), [`posterGeometry.test.mjs`](../../frontend/tests/posterGeometry.test.mjs) |
| API contracts and partner access | [`test_openapi_contract.py`](../../backend/tests/test_openapi_contract.py), [`test_partner_catalog_api.py`](../../backend/tests/test_partner_catalog_api.py), [`test_event_coordinates_api.py`](../../backend/tests/test_event_coordinates_api.py), [`api-client.test.mjs`](../../frontend/tests/api-client.test.mjs) |
| Integration adapters (controlled upstream HTTP responses) | [`test_environment_context.py`](../../integration/tests/test_environment_context.py), [`test_partner_planning.py`](../../integration/tests/test_partner_planning.py), [`test_geocoding.py`](../../integration/tests/test_geocoding.py), [`context-planning.test.mjs`](../../frontend/tests/context-planning.test.mjs) |
| Mobile UI contracts, filtering and forms | [`figma-auth-ui.test.mjs`](../../frontend/tests/figma-auth-ui.test.mjs), [`figma-theme.test.mjs`](../../frontend/tests/figma-theme.test.mjs), [`explore-filter-sheet.test.mjs`](../../frontend/tests/explore-filter-sheet.test.mjs), [`participant-ux.test.mjs`](../../frontend/tests/participant-ux.test.mjs), [`organizer-event-form.test.mjs`](../../frontend/tests/organizer-event-form.test.mjs) |
| Persistence, migration, seed and deployment safety | [`test_database.py`](../../backend/tests/test_database.py), [`test_migrations.py`](../../backend/tests/test_migrations.py), [`test_demo_seed.py`](../../backend/tests/test_demo_seed.py), [`test_stb_deploy.py`](../../backend/tests/test_stb_deploy.py), [`test_stb_infrastructure.py`](../../backend/tests/test_stb_infrastructure.py) |

## 3. Manual functional and integration test matrix

The matrix records reproducible procedures and scoped results. Evidence links open individual screenshots or sanitized logs; the screenshots are operator-supplied and require reviewer inspection. `REPORTED` indicates an operator-reported device outcome; `PASS` identifies supported API/automated results within the stated scope. The original mobile cancellation gap was subsequently addressed and the operator reported a successful device retest. Missing or partial evidence is explicitly identified. Use `<TEST-ID>-<description>.jpg` or `.png` for screenshots and `.txt` for sanitized logs.

For a freshly seeded environment, `localloop.demo.participant01@example.com` and `localloop.demo.organizer01@example.com` are the primary demo accounts. Other organizer suffixes `02` through `08` provide additional draft and cancellation scenarios; all eight organizer accounts share the operator-selected demo password. Obtain passwords privately. `Badminton Social Doubles` is the fictional full-capacity scenario; its initial primary participant is already waitlisted. Check the current date, event state, and existing registration before each test; use a fresh isolated fixture if a seeded event has ended or the primary participant has already registered.

### Authentication and participant flows

| ID | Procedure | Acceptance criterion | Status | Evidence |
| --- | --- | --- | --- | --- |
| AUTH-01 | Log in with a valid fictional participant, then organizer | Correct role-specific dashboard opens in each case | REPORTED | [Organizer dashboard](evidence/AUTH-01-organizer-dashboard.jpg); [Participant dashboard](evidence/AUTH-01-participant-dashboard.jpg) |
| AUTH-02 | Enter an incorrect password once | Clear error, no authenticated session | REPORTED | [Invalid login](evidence/AUTH-02-invalid-login.jpg) |
| AUTH-03 | Restart app after login, then log out and restart | Valid session restored; logout removes access | REPORTED | [Session restored](evidence/AUTH-03-session-restored.jpg) |
| AUTH-04 | Register a disposable account; repeat the email | Valid account can log in; duplicate rejected | REPORTED | [Duplicate email](evidence/AUTH-04-duplicate-email.jpg) |
| AUTH-05 | With a participant token, attempt organizer-only API on isolated data | Access denied; no event changes | PASS (isolated API) | [Pytest log](evidence/AUTH-05-forbidden.txt) |
| PRT-01 | Open Discover and Explore on the populated dataset | Published titles and posters render; drafts not public | REPORTED | [Discover](evidence/PRT-01-discover.jpg); [Explore](evidence/PRT-01-explore.jpg) |
| PRT-02 | Apply search, category, date and location filters; clear filters | Results match selected filters; reset works | REPORTED | [Filters](evidence/PRT-02-filters.jpg) |
| PRT-03 | Save an upcoming event, restart the app, then unsave | Local saved state persists on the same device; removal works | REPORTED | [Saved events](evidence/PRT-03-saved-events.jpg) |
| PRT-04 | Register for an upcoming open event with free capacity using an unregistered account | Confirmed result and My Events entry | REPORTED | [Registration confirmed](evidence/PRT-04-registration-confirmed.jpg) |
| PRT-05 | Attempt registration twice on the same fixture | No duplicate active registration | REPORTED | [Duplicate registration](evidence/PRT-05-duplicate-registration.jpg) |
| PRT-06 | Join an upcoming full waitlist-enabled fixture | Waitlisted result; Waitlist tab reflects it | REPORTED | [Waitlist](evidence/PRT-06-waitlist.jpg) |
| PRT-07 | Attempt registration outside the allowed window or after completion | Registration unavailable/rejected; no new record | REPORTED | [Registration closed](evidence/PRT-07-registration-closed.jpg) |
| PRT-08 | Register with a valid interest option and explicit consent | Valid answer submitted with the correct question ID | REPORTED | [Interest consent](evidence/PRT-08-interest-consent.jpg) |
| PRT-09 | Select an answer but leave consent unchecked; register on another fixture | Registration succeeds without submitting the answer | REPORTED | [Shared confirmation (result only)](evidence/PRT-04-registration-confirmed.jpg); [Payload tests](../../frontend/tests/participant-flow.test.mjs); [Consent/optional-answer tests](../../backend/tests/test_audience_insights_api.py); Case-specific pre-submit evidence not supplied |
| PRT-10 | Register on an event without questions or with questionnaire load failure | Registration remains possible without optional answers | REPORTED | [Shared confirmation (result only)](evidence/PRT-04-registration-confirmed.jpg); [Payload tests](../../frontend/tests/participant-flow.test.mjs); [Consent/optional-answer tests](../../backend/tests/test_audience_insights_api.py); Case-specific pre-submit evidence not supplied |
| PRT-11 | Reconfirm attending, unsure or not attending on eligible registration | Intent persisted separately from actual attendance | REPORTED | [Reconfirmation](evidence/PRT-11-reconfirmation.jpg) |
| PRT-12 | Cancel a disposable registration via confirmation screen | Correct cancelled state and updated capacity/roster | REPORTED | [Cancellation](evidence/PRT-12-cancellation.jpg) |
| PRT-13 | Generate an eligible waitlist offer in an isolated fixture; accept before expiry | Offer acceptance produces the correct registration state; expired/invalid offers rejected | PASS (4 isolated API tests); device NOT RUN | [Pytest log](evidence/PRT-13-seat-offer.txt); Device screenshot pending |
| PRT-14 | Open notifications, mark one read, reopen | Correct recipient's messages and unread count | REPORTED | [Notifications](evidence/PRT-14-notifications.jpg) |
| PRT-15 | View past participation and checked-in fixture | Past state and stored attendance display correctly | REPORTED | [Past participation](evidence/PRT-15-past-participation.jpg) |

### Organizer flows

| ID | Procedure | Acceptance criterion | Status | Evidence |
| --- | --- | --- | --- | --- |
| ORG-01 | Create a draft with valid fields; reopen | Same draft persists, no duplicate event | REPORTED | [Draft](evidence/ORG-01-draft.jpg) |
| ORG-02 | Try invalid capacity, past start and end before start | Form rejects invalid input | REPORTED | [Validation](evidence/ORG-02-validation.jpg) |
| ORG-03 | Upload a permitted image, adjust framing, save and reopen | Poster and framing persist; public poster renders after publish | REPORTED | [Poster](evidence/ORG-03-poster.jpg) |
| ORG-04 | Add interest question with 2–6 distinct options; save and reopen | Prompt and options persist | REPORTED | [Questions](evidence/ORG-04-questions.jpg) |
| ORG-05 | Add more questions across draft saves; attempt a fourth and duplicates | Limit three; invalid options/prompts rejected | REPORTED | [Question limit](evidence/ORG-05-question-limit.jpg) |
| ORG-06 | Publish a valid draft; browse as participant | Published event becomes discoverable; questions available; draft-only configuration frozen | REPORTED | [Published](evidence/ORG-06-published.jpg) |
| ORG-07 | Modify an allowed field of a disposable published future event | Changes persist; affected participants receive appropriate update | REPORTED | [Event updated](evidence/ORG-07-event-updated.jpg) |
| ORG-08 | Inspect roster and reconfirmation summary; request reminders | Counts match fixture; repeated reminder does not duplicate notifications | REPORTED | [Reconfirmation](evidence/ORG-08-reconfirmation.jpg) |
| ORG-09 | Check in eligible confirmed participant; retry | Attendance recorded once; duplicate does not inflate counts | REPORTED | [Checkin](evidence/ORG-09-checkin.jpg) |
| ORG-10 | View ended event's audience summary/evidence | Attendance and no-show calculations match known records | REPORTED | [Automated audience assertions](../../backend/tests/test_audience_insights_api.py); Audience screenshot not supplied |
| ORG-11 | Compare consented groups with fewer than five vs sufficient counts per nonempty option | Small groups suppressed; eligible groups show aggregates, never raw answers | REPORTED | [Interest privacy](evidence/ORG-11-interest-privacy.jpg); [Privacy assertions](../../backend/tests/test_audience_insights_api.py) |
| ORG-12 | Cancel a disposable event | Event removed from public catalog; relevant participants notified | REPORTED (device retest after fix) | [Cancellation form](evidence/ORG-12-cancellation-form.jpg); [Cancellation confirmation](evidence/ORG-12-cancellation-confirmation.jpg); [Cancelled](evidence/ORG-12-cancelled.jpg); [Participant notification](evidence/ORG-12-participant-notification.jpg) |
| ORG-13 | Attempt owner-only operation on another organizer's fixture via API | Forbidden; data unchanged | PASS (isolated API) | [Pytest log](evidence/ORG-13-ownership.txt) |

### Live partner and utility integrations

Use organizer credentials privately. Select a future schedule within the provider's supported window and a real location; use a different future fixture for out-of-range tests. No booking or event publication is necessary for preview tests. CourtSlot availability is not a booking. AERIVA advice is not a safety guarantee. A valid empty or degraded response is not equivalent to a successful populated result.

| ID | Procedure | Acceptance criterion | Status | Evidence |
| --- | --- | --- | --- | --- |
| INT-01 | Open Choose from CourtSlot; change facility type; page if possible | Actual provider catalog and filtering returned | REPORTED | [Facilities](evidence/INT-01-facilities.jpg) |
| INT-02 | Open facility detail for selected date/time | Actual unit slots, status, capacity and freshness shown; empty slots handled distinctly | REPORTED | [Availability](evidence/INT-02-availability.jpg) |
| INT-03 | Select open facility, save draft, reopen | Facility ID/location persist; no reservation created | REPORTED | [Facility selected](evidence/INT-03-facility-selected.jpg) |
| INT-04 | Resolve public venue address via Geoapify | Candidate list, attribution and explicit selection | REPORTED | [Geocoding](evidence/INT-04-geocoding.jpg) |
| INT-05 | Select candidate; edit address manually; save/reopen | Valid selection retained; manual change clears stale coordinates/facility association | REPORTED | [Location](evidence/INT-05-location.jpg) |
| INT-06 | Set outdoor venue with coordinates and in-range schedule; open Environmental conditions | AERIVA assessment shows actual readings/status and timestamps | REPORTED | [Assessment](evidence/INT-06-assessment.jpg) |
| INT-07 | Request recommended time | Actual recommendation or explicit insufficient-data result; schedule unchanged | REPORTED | [Recommendation](evidence/INT-07-recommendation.jpg) |
| INT-08 | Choose date far beyond forecast horizon | Clear out-of-range/insufficient-data state; event form remains usable | REPORTED | [Forecast fallback](evidence/INT-08-forecast-fallback.jpg) |
| INT-09 | Set indoor venue or online format | Environmental planning disabled or not applicable | REPORTED | [Not applicable](evidence/INT-09-not-applicable.jpg) |
| INT-10 | Simulate timeout, invalid response, missing key and 429 using automated tests/local mock | Bounded retry, explicit degraded state; no fabricated readings/availability | PASS (65 controlled integration tests); live outage NOT RUN | [Pytest log](evidence/INT-10-provider-fallback.txt) |
| INT-11 | Authorized partner calls `/api/public/events` using its own key; repeat once without key on test service | Published metadata only, no personal records; missing key rejected | PASS (18 isolated contract tests and internal deployed checks); external partner-origin request NOT RUN | [Pytest log](evidence/INT-11-partner-contract.txt); [Deployed check](evidence/INT-11-partner-catalog.txt) |

Capture actual provider `source`, `status`, `cached`, `reason` and relevant timestamps if available; never expose the Authorization or X-API-Key headers. If a provider returns insufficient data, record that actual outcome rather than marking the populated-data criterion as passed. The [integration service guide](../../integration/README.md) documents the request contracts.

## 4. Nonfunctional evaluation and operations

| ID | Criterion / measurement | Baseline evidence or procedure | Evidence |
| --- | --- | --- | --- |
| SEC-01 | Password hashing, JWT authentication and role/ownership boundaries | Source and backend tests; verify unauthorized operations on isolated fixtures | [Authorization log](evidence/AUTH-05-forbidden.txt), [ownership log](evidence/ORG-13-ownership.txt) |
| SEC-02 | Data minimization, optional consent, withdrawal and aggregate suppression | Audience tests; verify no individual answers in organizer/partner outputs | [Audience tests](../../backend/tests/test_audience_insights_api.py) |
| SEC-03 | Provider credential separation and HTTPS | Controlled integration tests; check configuration without printing secrets | [Integration log](evidence/INT-10-provider-fallback.txt), [public health](#follow-up-accessibility-evidence--rel-01) |
| REL-01 | Core and integration health via gateway | CI smoke PASS; record live endpoint status/time separately | [Health evidence](#follow-up-accessibility-evidence--rel-01) |
| REL-02 | SQLite integrity and referential integrity | PASS on a consistent production snapshot; see recorded measurements below | [Snapshot integrity](#rel-02--production-snapshot-integrity) |
| REL-03 | Migration and repeat seed safety | CI and seed tests PASS; rehearse on disposable DB; check poster file count and rerun behavior | [Seeder tests](../../backend/tests/test_demo_seed.py), [CI baseline](#2-verified-automated-baseline) |
| REL-04 | Backup and recovery | Automated deployment failure-path tests PASS; rehearse restore on isolated copy, not production | [Deployment tests](../../backend/tests/test_stb_deploy.py); restore rehearsal pending |
| REL-05 | External fault tolerance | Controlled HTTP contract tests PASS; distinguish live provider success from fallback | [Controlled provider tests](evidence/INT-10-provider-fallback.txt) |
| PERF-01 | Public HTTPS response latency | Measure count, HTTP codes, median/p95/max and failures using procedure below | [Raw timing CSV](evidence/localloop-latency-results.csv) |
| PERF-02 | STB resource utilization | Capture CPU/memory/disk at idle and during ordinary app browsing; compare configured limits | [Resource snapshots](#perf-02--container-resource-utilization) |
| PERF-03 | Poster delivery and storage | Measure actual file count/bytes and representative image loading; do not estimate from design resolution | [Poster storage](#perf-03--poster-storage); delivery timing pending |
| UX-01 | Usability and visual consistency | Compare physical-device screens against approved design; record device, observed defects and retest | [Functional evidence matrix](#3-manual-functional-and-integration-test-matrix) |
| APK-01 | Standalone Android operation | Install signed APK, stop Metro, test over mobile data and record APK hash/version | Historical baseline: pending; final operator-reported acceptance in [Section 5](#android-release-regression--15-december-2026); network conditions not recorded |

The configured limits below are deployment settings, not measured consumption. Actual samples are recorded separately in the measurement record:

| Container | Memory limit | CPU limit |
| --- | ---: | ---: |
| Core | 256 MiB | 0.50 |
| Integration | 192 MiB | 0.50 |
| Gateway | 64 MiB | 0.25 |
| Total | 512 MiB | 1.25 |

Host Nginx, native cloudflared and other workloads are not included. See [`compose.yaml`](../../infra/compose.yaml). No SLA, load capacity, crash rate, uptime percentage or device performance claim is established by these settings.

### Read-only deployment evidence (STB operator)

Run on the authorized STB; commands below do not restart services or modify the database. Save sanitized output to the private evidence location. Use `date -Is` to preserve timezone.

```bash
date -Is
uname -m
cat /mnt/stb-storage/localloop-deploy/current
systemctl is-enabled localloop-deploy.timer
systemctl list-timers localloop-deploy.timer
docker ps --filter label=com.docker.compose.project=localloop
docker stats --no-stream localloop-core-1 localloop-integration-1 localloop-gateway-1
free -h
df -h /mnt/stb-storage
curl -fsS --max-time 10 http://127.0.0.1:8765/api/health; echo
curl -fsS --max-time 10 http://127.0.0.1:8765/api/context/health; echo
```

Repeat `docker stats --no-stream` at recorded times during ordinary browsing and planning. A snapshot is not a peak or sustained-load test. Verify public health separately from a device outside the STB network. Do not claim live partner connectivity from `/api/context/health` alone.

Use the [infrastructure runbook](../../infra/README.md) for operator-approved backups and migration. For a backup copy (not the active database), use this read-only check, replacing the path with the verified snapshot:

```bash
python3 - /path/to/verified-backup.sqlite3 <<'PY'
import sqlite3, sys
from pathlib import Path
p = Path(sys.argv[1]).resolve(strict=True)
with sqlite3.connect(p.as_uri() + '?mode=ro', uri=True) as db:
    integrity = db.execute('PRAGMA integrity_check').fetchall()
    fk = db.execute('PRAGMA foreign_key_check').fetchall()
    print('Integrity:', integrity)
    print('Foreign-key violations:', len(fk))
    assert integrity == [('ok',)] and not fk
PY
```

Poster storage (operator only; counts all existing poster files, not just demo posters):

```bash
VOLUME_PATH=$(docker volume inspect localloop_sqlite-data --format '{{.Mountpoint}}')
find "$VOLUME_PATH/event-posters" -maxdepth 1 -type f -name '*.webp' | wc -l
du -sh "$VOLUME_PATH/event-posters"
```

### Low-rate public HTTPS latency sampling

From a laptop with normal authorized public access, use PowerShell and `curl.exe` (the client used for the successful retest). The procedure performs at most ten sequential requests per endpoint, one second apart, with a ten-second timeout. Each invocation opens a separate curl process. The total includes connection setup, TLS, network, ingress, service processing and response transfer; time to first byte (TTFB) includes connection overhead and is not isolated server computation time. Use a read-only public endpoint and never use this as a stress test.

```powershell
$BaseUrl = 'https://localloop.stei.fun'
$Endpoints = @('/api/health', '/api/context/health', '/api/events')
$Culture = [Globalization.CultureInfo]::InvariantCulture
$Results = @()
$Stop = $false
Write-Host "Assessment started: $((Get-Date).ToString('o'))"
foreach ($Endpoint in $Endpoints) {
    for ($i = 1; $i -le 10; $i++) {
        $Raw = curl.exe --silent --show-error --max-time 10 --output NUL `
            --write-out '%{http_code},%{time_total},%{time_starttransfer},%{size_download}' `
            "$BaseUrl$Endpoint"
        $ExitCode = $LASTEXITCODE
        $Parts = $Raw -split ','
        if ($ExitCode -ne 0 -or $Parts.Count -ne 4) {
            $Results += [PSCustomObject]@{
                Endpoint = $Endpoint; Sample = $i; Status = 0
                TotalMs = $null; TTFBMs = $null; Bytes = $null
                CurlExitCode = $ExitCode
            }
            Write-Warning "Transport or output failure; stop sampling."
            $Stop = $true
            break
        }
        $Status = [int]$Parts[0]
        $Results += [PSCustomObject]@{
            Endpoint = $Endpoint; Sample = $i; Status = $Status
            TotalMs = [math]::Round([double]::Parse($Parts[1], $Culture) * 1000, 2)
            TTFBMs = [math]::Round([double]::Parse($Parts[2], $Culture) * 1000, 2)
            Bytes = [long]$Parts[3]; CurlExitCode = $ExitCode
        }
        if ($Status -ne 200) {
            Write-Warning "HTTP $Status; stop sampling and investigate."
            $Stop = $true
            break
        }
        Start-Sleep -Seconds 1
    }
    if ($Stop) { break }
}
$Results | Format-Table -AutoSize
$Results | Export-Csv "$HOME\Downloads\localloop-latency-results.csv" -NoTypeInformation
```

Keep the raw CSV and timestamp. Depending on system locale, CSV decimal values may use a comma; interpret numeric fields accordingly. Calculate mean, median, nearest-rank p95 (sorted successful sample at rank `ceil(0.95 * n)`, ranks start at 1), minimum and maximum using only HTTP 200 samples. Count HTTP and transport failures separately and report the number actually attempted. The command above records a transport failure as status 0, which is not an HTTP response. This is a revised reproduction procedure with a stricter stop-on-error policy than the historical runs; do not overwrite their evidence.

Record the network type, client location at city level, deployed revision, UTC timestamp and response status. With ten successful samples, nearest-rank p95 equals the largest sample; treat these results as a small descriptive sample, not a robust tail-latency benchmark. No formal latency target is defined here. Stop on denied access, rate limiting or other failure; investigate through the authorized operator rather than trying to bypass restrictions.

### Measurement record — 2026-12-09

Source: operator-supplied terminal output from `docker stats --no-stream`, `free -h`, `df -h`, the poster directory count and `du -sh`, the initial public HTTPS sampling output, the subsequent curl response and gateway health logs, and `localloop-latency-results.csv`. These are actual reported observations, not CI measurements or an independently repeated experiment. The exact resource-snapshot times, deployed release SHA, and workload labels were not included. The automated baseline in Section 2 remains a separate, revision-pinned record. The mobile device and network are recorded in Section 1; the latency client's network and location were not separately recorded.

#### PERF-02 — container resource utilization

| Container | Configured memory limit | Snapshot 1 memory | Snapshot 1 memory % | Snapshot 1 CPU % | Snapshot 2 memory | Snapshot 2 memory % | Snapshot 2 CPU % |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Core | 256 MiB | 81.37 MiB | 31.78% | 0.43% | 81.35 MiB | 31.78% | 0.46% |
| Integration | 192 MiB | 38.03 MiB | 19.81% | 0.42% | 37.90 MiB | 19.74% | 0.64% |
| Gateway | 64 MiB | 2.883 MiB | 4.50% | 0.00% | 2.562 MiB | 4.00% | 6.34% |
| Combined | 512 MiB | 122.283 MiB | 23.88% | 0.85% | 121.812 MiB | 23.79% | 7.44% |

Individual memory percentages are as printed by Docker; combined memory percentages are calculated from the displayed values and rounded. CPU percentages are Docker's reported values, summed descriptively, not normalized against the 1.25-CPU combined quota or total host capacity. All three containers were below their individual memory limits in both snapshots. Combined memory changed by only 0.471 MiB between the snapshots. The gateway's CPU sample rose from 0.00% to 6.34%; the workload at each sample is unknown, so these results cannot be assigned to idle versus browsing/planning conditions or attributed to a particular request. No sustained-load, peak-memory, throughput, or long-term stability claim follows from these two samples. Process counts were Core 3 then 2, integration 2 then 2, and gateway 2 then 2.

#### Host resource snapshot

| Resource | Total | Used | Available / free | Utilization |
| --- | ---: | ---: | ---: | ---: |
| RAM | 1.9 GiB | 1.2 GiB | 716 MiB available (56 MiB free) | — |
| Swap | 958 MiB | 46 MiB | 912 MiB free | — |
| Root filesystem (`/`) | 5.7 GiB | 4.3 GiB | 1.5 GiB available | 75% |
| External storage (`/mnt/stb-storage`) | 29 GiB | 3.8 GiB | 24 GiB available | 14% |

Values retain the rounding of the supplied `free -h` and `df -h` output. Available RAM is the useful estimate for new allocations; free RAM alone excludes reclaimable cache. Host memory and disk figures include other workloads and are not attributable solely to LocalLoop. Docker overlay mounts repeat the external filesystem capacity and must not be summed. External storage has substantial remaining capacity in this snapshot; root storage is more constrained. Continue monitoring both filesystems and retain database/media backups off-device.

#### PERF-03 — poster storage

- Observed WebP file count: **41**, across all stored posters, including any non-seed files.
- Poster directory disk usage: **1.4M** (`du -sh`, approximately 1.4 MiB).
- Approximate allocated storage per counted file: 35 KiB, calculated from the rounded directory total; not an exact mean encoded file size. The directory total can include non-WebP files and filesystem allocation overhead.

Storage measurement is recorded. Image delivery latency, per-file sizes, and correspondence of all files to database event records were not measured in this assessment. The count alone does not establish 41 seeded events.

#### PERF-01 — public HTTPS sampling, failed initial run

Start time: `2026-12-09T11:50:43.441028+00:00` (18:50:43 WIB). Base URL: `https://localloop.stei.fun`. The original script used Python `urllib.request.urlopen` with its default client headers, a ten-second timeout and one-second spacing. It attempted ten requests to each of three public endpoints.

| Endpoint | Attempts | HTTP 200 | HTTP 403 | Median / p95 / max successful latency |
| --- | ---: | ---: | ---: | --- |
| `/api/health` | 10 | 0 | 10 | Not available |
| `/api/context/health` | 10 | 0 | 10 | Not available |
| `/api/events` | 10 | 0 | 10 | Not available |
| Total | 30 | 0 | 30 | Not available |

**Outcome at the time: FAIL for this public-access probe; latency assessment initially BLOCKED.** The observed request success rate was 0/30, and the HTTP 403 rate was 30/30 for this client in this run. No successful response times were collected. This is not evidence of zero service uptime, a measured backend processing delay, failed partner integrations, or a universal access problem. The denied responses were not captured with headers/body, and no matching denial was identified in the supplied gateway log excerpt, so the layer issuing the 403 and its cause remain unconfirmed. A client-specific access policy, ingress rule or intermediary is possible; do not assume a particular Cloudflare rule or modify security settings without diagnosis. The revised sampling procedure above stops on failure to avoid repeatedly sending rejected requests.

##### Diagnose and retest

1. On the authorized STB, run the two loopback health checks in the deployment evidence section above. Also check the catalog using `curl -sS --max-time 10 -o /dev/null -w 'HTTP %{http_code}\n' http://127.0.0.1:8765/api/events`. Local success would separate the running gateway/services from the public ingress path, but would not prove that all external clients can connect.
2. From the original measurement laptop, make one ordinary public request and inspect response headers and body (PowerShell):

   ```powershell
   curl.exe -sS --max-time 10 -i https://localloop.stei.fun/api/health
   ```

   Record HTTP status, timestamp, response type, any request/correlation ID (for example `CF-Ray` if present) and a sanitized error excerpt. Compare with the response obtained in the existing mobile application or normal browser, and with a legitimate external-network test. Do not publish cookies, credentials, or full sensitive headers. A Cloudflare header by itself does not prove which layer denied the request.
3. Ask the operator to correlate the failed request with gateway/host Nginx logs and, if applicable, Cloudflare security events. Check proxy configuration and the intended API access policy. Do not disable protections or repeatedly vary client headers to evade a security rule. If a legitimate API client is incorrectly blocked, correct the narrowly scoped rule through the authorized operator and verify intended access.
4. Only after normal authorized access returns HTTP 200, repeat the low-rate HTTPS measurement above. Record the new timestamp, client/network, deployed revision, HTTP counts and successful latency statistics in an additional row/table. Keep the failed initial run as historical evidence. Do not substitute local-loopback latency for public HTTPS latency.

##### Follow-up accessibility evidence — REL-01

- At `2026-12-09T11:56:37Z` (18:56:37 WIB), the operator's Windows `curl.exe` request to the public `/api/health` endpoint returned HTTP 200, `Content-Type: application/json`, `Server: cloudflare`, `cf-cache-status: DYNAMIC`, and body `{"status":"ok"}`.
- The supplied gateway log excerpt contains 20 successful internal `Wget` health probes (HTTP 200, 15 bytes each), from 11:47:15 to 11:56:48 UTC, approximately every 30 seconds. These are gateway-local Core health checks, not public client requests or integration-provider checks. No matching 403 or public curl request appears in this excerpt; absence from the excerpt does not locate the source of the denial.
- Public curl access was confirmed; the original Python client's rejection was not reproduced by that client. The precise 403 cause remains unresolved. No configuration change or service restart was reported as part of this retest. The successful curl response does not establish continuous uptime, independent network accessibility, or a healthy external provider.

#### PERF-01 — successful public HTTPS retest

Source: operator-supplied [raw timing CSV](evidence/localloop-latency-results.csv), following the successful curl health diagnostic on 9 December 2026. The measurement used Windows PowerShell and `curl.exe`, ten sequential requests per endpoint with one-second spacing and a ten-second timeout. The CSV contains endpoint, sample index, HTTP status, total time, time to first byte, and downloaded bytes. Comma-decimal numeric values were parsed as decimals. The exact retest start time, client network/location, and deployed SHA were not included in the CSV; do not infer them from the diagnostic timestamp or the mobile device environment.

| Endpoint | Requests | HTTP 200 | Failed | Mean (ms) | Median (ms) | p95 (ms) | Min (ms) | Max (ms) | Median TTFB (ms) | Bytes/response |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `/api/health` | 10 | 10 | 0 | 434.91 | 354.74 | 885.68 | 205.42 | 885.68 | 354.57 | 15 |
| `/api/context/health` | 10 | 10 | 0 | 300.05 | 304.70 | 413.77 | 227.34 | 413.77 | 304.56 | 15 |
| `/api/events` | 10 | 10 | 0 | 511.16 | 481.94 | 849.11 | 286.07 | 849.11 | 441.62 | 33,163 |

**Outcome: PASS for the recorded curl-based public access retest (30/30 HTTP 200).** Successful HTTPS timing is now recorded, superseding the initial measurement blocker but not erasing the failed run. All 30 total durations were below 1,000 ms. The catalog returned 33,163 bytes per request (approximately 32.4 KiB), with a median of 481.94 ms. The integration health endpoint had the narrowest observed range. Health endpoints do not call external providers or establish partner availability. The larger catalog response and different processing path make its timing distinct from a health probe. No formal response-time requirement, sustained throughput, concurrency limit, or production-wide availability estimate was tested. With ten samples per endpoint, p95 equals the maximum; report these as descriptive measurements, not a tail-latency SLA. HTTP success alone does not validate every catalog field.

##### Raw retest timing evidence

The table preserves all 30 recorded observations from the CSV; every response status was HTTP 200. Values are milliseconds, shown as total time / TTFB. Downloaded bytes were constant within each endpoint as recorded above. The [timing CSV (original values, LF line endings)](evidence/localloop-latency-results.csv) is available for independent recalculation.

| Sample | Core health total / TTFB | Integration health total / TTFB | Event catalog total / TTFB |
| ---: | ---: | ---: | ---: |
| 1 | 256.00 / 255.35 | 413.77 / 413.64 | 849.11 / 836.75 |
| 2 | 289.25 / 288.79 | 312.37 / 312.15 | 336.85 / 321.34 |
| 3 | 468.65 / 468.53 | 279.38 / 279.21 | 588.75 / 560.01 |
| 4 | 433.47 / 433.29 | 275.39 / 275.25 | 465.49 / 454.88 |
| 5 | 402.24 / 402.07 | 306.64 / 306.51 | 759.12 / 643.24 |
| 6 | 305.84 / 305.61 | 302.76 / 302.60 | 498.39 / 481.49 |
| 7 | 795.35 / 795.21 | 227.34 / 227.19 | 366.92 / 364.58 |
| 8 | 307.23 / 307.07 | 312.22 / 312.06 | 286.07 / 271.09 |
| 9 | 885.68 / 885.36 | 234.82 / 234.67 | 425.99 / 367.49 |
| 10 | 205.42 / 205.28 | 335.85 / 335.70 | 534.90 / 428.35 |

#### REL-02 — production snapshot integrity

Source: operator-supplied STB terminal output, `2026-12-09T12:08:08+00:00` (19:08:08 WIB). The assessment held the deployment lock, used the SQLite backup API with a read-only production connection, and checked the resulting snapshot. No restore was attempted.

| Measurement | Actual result |
| --- | --- |
| Deployed release | `deploy-c017196eddae4f53c179d763f3c92fa664ef6299` |
| SQLite version | 3.46.1 |
| `PRAGMA integrity_check` | `ok` |
| `PRAGMA foreign_key_check` | 0 violations |
| Migration history | 1, 2, 3, 4, 5, 6, 7, 8, 9, 10 |
| Schema version | 10 |
| Snapshot verification | PASS |
| Snapshot filename | `localloop-20261209T120808Z.sqlite3` |
| Snapshot size / permissions | 356 KiB (rounded `ls -lh` output); `-rw-------` |
| SHA-256 | `2fccb465d6ddadd81947b4a6cf7c9c6d81e46efb20551942b4870803d5256263` |
| Core and integration health after backup | Both returned `{"status":"ok"}` |

**Outcome: PASS for REL-02.** The supplied output verifies the snapshot's structural and referential integrity, migration history, and service health after backup. It does not prove every business invariant, continuous availability, an off-device backup, or a successful restore. Retain the private snapshot separately from the repository and record an isolated restore rehearsal if performed. Do not publish the SQLite file.

#### Assessment completion status

| Measurement | Status / observed result | Evidence source |
| --- | --- | --- |
| PERF-01 Public HTTPS latency | Recorded; initial probe FAIL (30 HTTP 403), curl retest PASS (30 HTTP 200); timing statistics above | Initial script output, 2026-12-09 11:50 UTC; operator-supplied retest CSV |
| PERF-02 Container and host resources | Recorded; two container snapshots and one host snapshot | Operator-supplied `docker stats`, `free -h`, `df -h` |
| PERF-03 Poster storage and delivery | Storage recorded; delivery timing NOT RUN | Operator-supplied `find`, `du -sh` |
| REL-01 Live service health | CI smoke PASS; 20 internal gateway Core health probes HTTP 200; public curl Core/integration health HTTP 200; initial Python probe FAIL retained | CI evidence in Section 2, operator gateway logs, public curl response and retest CSV |
| REL-02 Backup integrity and foreign-key check | PASS; consistent snapshot, integrity ok, 0 FK violations, schema 10; both services healthy after backup | Operator terminal output, 2026-12-09 12:08 UTC |
| UX-01 Manual functional observations and startup/visual evaluation | 38/44 original operator-reported passes; ORG-12 subsequently reported passed; screenshot review pending; PRT-13 device retest pending | Operator tracker and linked evidence in Section 3 |
| APK-01 Standalone Android operation | Historical 9 December baseline: NOT RUN; superseded for the reported acceptance scope on 15 December | [Android release regression](#android-release-regression--15-december-2026) |

These records are suitable for a descriptive evaluation of observed resource use, successful public HTTPS timing and the client-specific access discrepancy. The exact cause of the initial access failure is not established. No performance SLA, peak-load headroom, independent uptime estimate, or case-level mobile pass rate is established. Manual case reports are tracked separately from independently reviewed evidence. No verified device pass rate is established.

## 5. Manual evidence and release regression

### Operator-reported mobile execution and evidence scope

On 10 December 2026 the operator supplied tracker outcomes and 37 screenshot filenames, then reported successful cancellation testing with four additional filenames. Section 3 links the 41 unique JPEGs directly to their test cases. The screenshots have not been independently inspected by the documentation author. The previously recorded device is Xiaomi 13T / Android 16 / Expo Go 58.0.5 on Wi-Fi; exact per-case execution times, mobile commit and network for each screenshot were not supplied. The deployment revision in REL-02 is not proof of the mobile checkout revision. Review all screenshots for sensitive information before committing; keep unredacted originals private.

The original tracker records 38 reported passes (86.4% of 44 planned cases), one blocked mobile case, and five not run. This is a historical reported completion figure, not an independently verified pass rate. Subsequent targeted tests provide API-level evidence for AUTH-05, ORG-13, PRT-13, INT-10 and INT-11; INT-11 also has deployed internal evidence. Do not count these API-level results as new mobile-device passes. ORG-12 was blocked at the original baseline; the operator subsequently committed the mobile cancellation fix, reported all tests passing, and documented the device retest. This is a reported result, not a separately inspected image or CI log. PRT-13 still lacks device evidence. All 44 cases now have a reported outcome or scoped API/automated evidence, but this does not establish a 44/44 physical-device pass rate.

A generic confirmation screenshot can illustrate PRT-04, PRT-09 and PRT-10, but it cannot distinguish their inputs or prove that optional answers were omitted. Retain the existing frontend/backend consent assertions and collect separate pre-submit screenshots or sanitized request evidence if case-specific verification is required. Similarly, a privacy screenshot does not prove the full suppression algorithm; cite the automated audience tests for that assertion.

### Targeted regression results and reproducible checks

Run the following from the repository root using the installed development dependencies from Section 2. These commands use test fixtures and mocked provider responses, not production mutations. Record new outputs separately; the historical CI run in Section 2 already covers these suites. The following targeted reruns were supplied on 10 December 2026 from Windows, Python 3.11.9, pytest 9.2.0. The exact local checkout SHA and execution timestamps were not recorded.

```powershell
python -m pytest backend/tests/test_organizer_api.py -k "test_unauthed_and_participant_cannot_create_or_publish or test_another_organizer_cannot_publish_event" -v
python -m pytest backend/tests/test_reconfirmation_offer_api.py -k "test_offer_acceptance_confirms_recipient_and_is_idempotent or test_expired_offer_transitions_and_allocates_to_next_waiting_user or test_other_participant_cannot_accept_or_discover_offer or test_cancelled_offer_cannot_be_accepted" -v
python -m pytest backend/tests/test_notifications_api.py -k test_event_cancellation_notifies_active_users_exactly_once -v
python -m pytest integration/tests -v
python -m pytest backend/tests/test_partner_catalog_api.py -v
```

| ID | Current disposition / next verification |
| --- | --- |
| AUTH-05 | PASS: 1 selected test; participant create/publish rejection and unauthenticated access rejection. [AUTH-05-forbidden.txt](evidence/AUTH-05-forbidden.txt). |
| PRT-13 | PASS: 4 isolated API tests covering offer acceptance, expiry, authorization, cancellation and idempotence. [PRT-13-seat-offer.txt](evidence/PRT-13-seat-offer.txt). Device execution NOT RUN. |
| ORG-12 | Originally blocked because the mobile action was missing. After the cancellation UI fix, the operator reported successful tests and device retest; [form](evidence/ORG-12-cancellation-form.jpg), [confirmation](evidence/ORG-12-cancellation-confirmation.jpg), [cancelled state](evidence/ORG-12-cancelled.jpg), [participant notification](evidence/ORG-12-participant-notification.jpg). Exact post-fix commit and runner totals not supplied; no new CI baseline asserted. Core cancellation accepts a nonblank reason (1–500 characters). |
| ORG-13 | PASS: 1 selected test; non-owner publication rejected (403). [ORG-13-ownership.txt](evidence/ORG-13-ownership.txt). |
| INT-10 | PASS: 65 controlled integration tests; timeout, retries, rate limits, malformed responses, empty data and missing credentials. [INT-10-provider-fallback.txt](evidence/INT-10-provider-fallback.txt). Never induce provider outages or quota exhaustion in production. |
| INT-11 | PASS: 18 isolated contract tests ([INT-11-partner-contract.txt](evidence/INT-11-partner-contract.txt)) plus deployed internal read-only checks reported below. External partner-origin requests are not verified. |

#### Targeted test execution evidence

| Test ID | Passed | Duration | Evidence |
| --- | ---: | ---: | --- |
| AUTH-05 | 1 | 6.07 s | [AUTH-05-forbidden.txt](evidence/AUTH-05-forbidden.txt) |
| ORG-13 | 1 | 3.14 s | [ORG-13-ownership.txt](evidence/ORG-13-ownership.txt) |
| PRT-13 | 4 | 6.83 s | [PRT-13-seat-offer.txt](evidence/PRT-13-seat-offer.txt) |
| INT-10 | 65 | 32.58 s | [INT-10-provider-fallback.txt](evidence/INT-10-provider-fallback.txt) |
| INT-11 (isolated) | 18 | 9.46 s | [INT-11-partner-contract.txt](evidence/INT-11-partner-contract.txt) |
| Total | 89 | 58.08 s | Five separate reruns |

All five runs reported one Starlette TestClient deprecation warning each and no failures. These are reruns of existing tests, not additional unique test cases; do not add 89 to the historical 569-case baseline. The linked logs are sanitized excerpts of the uploaded output; original local paths and credential-like fixture parameters were removed or redacted. Keep full original logs privately.

#### INT-11: deployed internal partner catalog check

The operator supplied the following output on 10 December 2026 from the read-only check against Core inside its running container (`http://127.0.0.1:8765/api/public/events`). The actual execution timestamp and deployed revision for this particular check were not printed in the supplied excerpt.

| Request | HTTP status | Observed result |
| --- | ---: | --- |
| Configured incoming AERIVA key | 200 | 41 events; published-only and allowed metadata field assertions PASS |
| Configured incoming CourtSlot key | 200 | 41 events; published-only and allowed metadata field assertions PASS |
| Missing key | 401 | `INVALID_API_KEY`; rejection PASS |
| Invalid key | Not recorded | Covered by isolated contract tests, not this deployed excerpt |

The configured-key and missing-key checks passed. The catalog count is a snapshot, not a fixed requirement. The internal check does not establish successful requests from the partners' own networks, nor confirm their applications consume the catalog. Never print the actual keys, JWTs, or private account records. See the [sanitized operator excerpt](evidence/INT-11-partner-catalog.txt); keep any original terminal output privately.

For each execution, append a record using this format:

| Test ID | Time / revision | Device / environment | Actual result | Status | Evidence |
| --- | --- | --- | --- | --- | --- |
| `<ID>` | `<ISO time / SHA>` | `<device, OS, mode, API origin>` | `<observed behavior>` | `NOT RUN` | `<sanitized file or access-controlled link>` |

For future Android release builds, record the version, source commit and SHA-256 (PowerShell: `Get-FileHash -Algorithm SHA256 .\Aplikasi_Release.apk`). Install on an authorized Android device, stop Metro and confirm startup, authentication, posters, registration, organizer management, external integrations, session persistence and logout over mobile data. Retest relevant cases from the matrix with `APK` in the environment field; Expo Go results are not automatically release results. Record the actual APK distribution link only after a successful build and installation. The corrected 15 December release record follows; it does not establish that the entire procedure was executed.

### Android release regression — 15 December 2026

This supplemental record preserves the earlier Expo Go baseline and historical `APK-01` pending entry. The first standalone build exhibited a blank screen during live login/logout transitions; reopening the app restored the expected screen. Navigation changes and diagnostic runs followed. Production Expo Go bundle delivery was inconsistent, so the earlier experiments do not isolate the root cause. The corrected standalone APK was subsequently reported successful by the operator, with the diagnostic header removed.

| Release attribute | Recorded value |
| --- | --- |
| Version / Android package | `0.1.0` / `fun.stei.localloop` |
| Build profile / environment | `submission` / `production` |
| Artifact type | Standalone Android APK, internal distribution |
| API origins | `https://localloop.stei.fun` (Core and Context Integration) |
| Test device | Xiaomi 13T / Android 16 (operator-reported) |
| Release code reference | [`a572ac04738578787aadf8a0d063143a1b55aff7`](https://github.com/aucloire/LocalLoop/commit/a572ac04738578787aadf8a0d063143a1b55aff7), [PR #43](https://github.com/aucloire/LocalLoop/pull/43) |
| Filename | `Aplikasi_Release.apk` |
| Exact size | 98,523,433 bytes (93.96 MiB) |
| SHA-256 | `bafe041bedfb7d6a8ed05d6b4d27438ee6fb65211994c8f38ac4ef40e10931f9` |
| EAS build ID | [`697d3315-900e-452b-9489-4f6eaf68c129`](https://expo.dev/accounts/localloop-team/projects/localloop/builds/697d3315-900e-452b-9489-4f6eaf68c129) |
| Android version code / Expo SDK | `1` / `58.0.0` |
| EAS build time | 15 December 2026, 18:29:13–18:46:42 WIB (17 min 29 s) |
| EAS build status | Finished |
| Build fingerprint | `0a66c499311636b8e9a5bcae911c637f7c163bae` |
| EAS application archive | [Final APK](https://expo.dev/artifacts/eas/gWCqucwTqhI8BqxxhQf2B0oGiF0cYb4_-dNulyiDovg.apk) |
| Submission mirror | Pending publication |

| ID | Acceptance scenario | Result |
| --- | --- | --- |
| APK-R01 | Application opens without Metro or Expo Go | REPORTED |
| APK-R02 | Temporary diagnostic header is absent | REPORTED |
| APK-R03 | Organizer login | REPORTED |
| APK-R04 | Organizer logout | REPORTED |
| APK-R05 | Participant login | REPORTED |
| APK-R06 | Participant logout | REPORTED |
| APK-R07 | Dashboard tabs and event details | REPORTED |
| APK-R08 | Account registration | REPORTED |
| APK-R09 | Android Back cannot access protected screens after logout | REPORTED |
| APK-R10 | Authenticated session persists after restarting | REPORTED |

#### Release evidence inventory

The following seven operator-supplied evidence images are already tracked under `docs/testing/evidence/`. They have not been independently inspected; their presence does not prove every acceptance criterion or establish that sensitive content has been reviewed.

| Filename | Intended evidence |
| --- | --- |
| [`APK-01-build-success.png`](evidence/APK-01-build-success.png) | Successful EAS build |
| [`APK-02-launcher-icon.jpg`](evidence/APK-02-launcher-icon.jpg) | Installed application icon |
| [`APK-03-illustrated-splash.jpg`](evidence/APK-03-illustrated-splash.jpg) | Illustrated launch screen |
| [`APK-04-login.jpg`](evidence/APK-04-login.jpg) | Standalone login screen |
| [`APK-05-participant-discover.jpg`](evidence/APK-05-participant-discover.jpg) | Participant Discover |
| [`APK-06-organizer-dashboard.jpg`](evidence/APK-06-organizer-dashboard.jpg) | Organizer Dashboard |
| [`APK-07-account-registration.jpg`](evidence/APK-07-account-registration.jpg) | Account registration |

Source: operator-confirmed standalone APK acceptance checklist, final file size and PowerShell SHA-256 output, and evidence filename inventory supplied on 15 December 2026. All ten scenarios were reported as passed. The EAS build listing subsequently supplied by the operator confirms the final build ID, source commit, version code, fingerprint, archive URL, and build times. Exact per-case timestamps and network conditions were not supplied. The checksum was transcribed from the operator's output, not recomputed from the binary by the documentation author. This record is not an independent device run or a claim that every earlier functional/integration test was repeated on the APK. Screenshots support visible states rather than proving all assertions. The initial EAS build `8f1aad35-4b55-4e73-acd4-d817ddfee40c` (commit `756781a1521d9e697448772081e0d69e9c135e2b`) completed compilation at 16:19:01 WIB on 15 December 2026 but failed live authentication acceptance. Do not distribute that superseded APK. The EAS archive link identifies the corrected build; its long-term availability and the submission mirror have not been verified.

## 6. Evaluation boundaries

- Demo catalog entries mix public event listings and fictional scenarios. Participation, capacities and original unofficial poster artwork are simulated; these are not real organizer attendance statistics or official ticket registration.
- Saved events are device-local, not a synchronized server-side favorites collection. In-app notifications are not device push or email delivery.
- CourtSlot is read-only facility discovery and availability; no reservations are made. AERIVA is advisory and limited by forecast horizon/data quality. Geoapify search requires explicit user selection. Missing upstream data must remain distinguishable from normal empty results.
- Current automated testing establishes the recorded assertions at the tested revision. Manual device, live provider, production resilience, usability and performance assessments require their own observations; no independent production load test or destructive recovery test is claimed.
- Use the historical baseline or final GitHub Actions verification record, as appropriate to the revision being discussed, and case IDs to cite reproducible results in external evaluation documents. Keep academic analysis, report formatting, personal credentials and submission-only artifacts outside the repository.
