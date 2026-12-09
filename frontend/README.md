# LocalLoop mobile app

The Expo Router application implements participant and organizer experiences against the LocalLoop Core and contextual planning APIs. It uses React Native, TypeScript, Inter fonts and Figma-derived theme tokens. Authentication and role routing use the server account; no role switch is available within an account.

## Getting started

Requirements: Node.js 22.13+ with npm, Git, and a compatible Expo Go application on Android or iOS. From the repository root:

```powershell
cd frontend
npm ci
if (!(Test-Path .env)) { Copy-Item .env.example .env }
npx expo start --clear
```

Scan the QR code with Expo Go on your phone. The phone and development machine must be able to reach the Metro server. If LAN discovery fails, check the network and firewall or use `npx expo start --tunnel` (requires internet and may install an additional tunnel helper).

## API configuration

Both variables are required, with no trailing path or credentials:

```dotenv
EXPO_PUBLIC_API_URL=https://localloop.stei.fun
EXPO_PUBLIC_INTEGRATION_API_URL=https://localloop.stei.fun
```

| Environment | Core URL | Integration URL |
| --- | --- | --- |
| Production | `https://localloop.stei.fun` | `https://localloop.stei.fun` |
| Local Python (Android emulator) | `http://10.0.2.2:8765` | `http://10.0.2.2:8780` |
| Local Docker gateway (Android emulator) | `http://10.0.2.2:8765` | `http://10.0.2.2:8765` |
| Physical phone, trusted LAN | `http://<laptop-lan-ip>:8765` | `http://<laptop-lan-ip>:8765` (gateway) or `:8780` (separate Python service) |

For a physical phone, local services must bind an accessible LAN interface; Docker has a separate `infra/compose.phone.yaml` override. Do not expose development services to untrusted networks. See [Core setup](../backend/README.md) and [deployment](../infra/README.md). Restart Metro after editing `.env`.

`EXPO_PUBLIC_*` values are bundled into the app. Never store JWT signing secrets, provider API keys, passwords or tunnel tokens in these variables.

## User flows

| Participant | Organizer |
| --- | --- |
| Discover, Explore, event details and saved events | Dashboard, event list and event wizard |
| Registration and optional interest questions | Poster upload and framing, question configuration, draft review and publication |
| Upcoming, waitlisted and past activities | Published event corrections and participant management |
| Participation details, cancellation, reconfirmation and inbox | Attendance, audience insights and evidence |
| Profile and account settings | CourtSlot facilities, Geoapify search and AERIVA advisory |

Questions are fetched using real event IDs; answers are optional and shared only with explicit consent. Organizers may add up to three questions to a draft, one per save, with two to six options each. The current API does not edit or delete saved questions. Aggregate distributions may be suppressed for privacy.

Saved events and session credentials use device-local storage; saved events are not synchronized with another phone. The inbox is in-app, not OS push. External availability is advisory; environmental recommendations never automatically reschedule an event.

## Source layout

- `app/`: Expo Router routes and role-aware navigation.
- `src/auth/`: session and account handling.
- `src/api/`: HTTP client and validated integration responses.
- `src/participant/`, `src/organizer/`: role-specific screens and logic.
- `src/ui/`, `src/theme.ts`: shared UI and design tokens.
- `assets/`: application design assets.
- `tests/`: Node-based frontend regression tests.

Reuse existing components and theme tokens for visual changes. Keep data fetching separate from presentation; do not fabricate API results for empty or unavailable states.

## Verification

```powershell
npm run typecheck
npm test
npm run expo:check
npx expo-doctor
```

Automated checks do not replace a physical-device test. Verify both account roles, catalog filters, posters, registration with and without consent, waitlist, reconfirmation, notifications, draft publication, attendance and audience insights. For the integration UI, test an open facility with a future time range, a confirmed address, supported forecast dates, dates outside the forecast horizon, and indoor venue handling. Use real provider responses; degraded states are expected when a provider cannot supply data.

## Android distribution

The Expo app configuration uses the name `LocalLoop`, slug/scheme `localloop`, Android application ID `fun.stei.localloop`, and version `0.1.0`. Check `app.json` for the current version and assets. Expo Go is a development client, not a standalone release APK.

For a standalone APK, configure an Expo/EAS project and an internal Android build profile with `android.buildType` set to `apk`, plus both production public API URLs. If an `eas.json` profile named `submission` is present in your checkout, run from `frontend/`:

```powershell
npx eas-cli@latest login
npx eas-cli@latest init
npx eas-cli@latest build --platform android --profile submission
```

Use the correct Expo project and preserve the existing Android signing key. Never commit keystores or signing credentials. Download the resulting APK from the authorized build page, install it on a physical device, stop Metro, and test against production over mobile data. A successful build alone is not proof of functional acceptance. No APK is generated by the backend container release workflow.
