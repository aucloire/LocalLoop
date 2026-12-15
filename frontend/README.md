# LocalLoop mobile app

The Expo Router application implements participant and organizer experiences against the LocalLoop Core and contextual planning APIs. The current dependency configuration uses Expo SDK 58, React Native 0.88.2, React 19.3.0, TypeScript, Inter fonts and Figma-derived theme tokens. Authentication and role routing use the server account; no role switch is available within an account.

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

Saved events and session credentials use device-local SecureStore storage. Saved events are scoped to the signed-in participant account, retain at most 50 event IDs, and are not synchronized with another phone. The inbox is in-app, not OS push. External availability is advisory; environmental recommendations never automatically reschedule an event.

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

At the [15 December 2026 verification revision](https://github.com/aucloire/LocalLoop/commit/9e852592842ae3cf153cbd23e4d2c0bcfef0fc0c), all 92 Node tests passed, along with TypeScript and Expo dependency checks. See the [final CI record](../docs/testing/README.md#final-automated-verification--15-december-2026).

## Android distribution

LocalLoop is distributed as a standalone Android APK. Expo Go and Metro are not required to run the installed release. No iOS or Play Store release is claimed.

| Setting | Value |
| --- | --- |
| App name / version | LocalLoop / `0.1.0` |
| Android application ID | `fun.stei.localloop` |
| Expo project | `@localloop-team/localloop` |
| EAS build profile / environment | `submission` / `production` |
| Distribution / artifact | Internal / APK |
| Development client | Disabled |
| Core and Context Integration API origin | `https://localloop.stei.fun` |

The app icon and native splash use the original brand assets configured in `app.json`. The illustrated launch screen uses the bundled Inter fonts and Figma-derived assets in `assets/brand/`. Both public API origins are embedded at build time through the `EXPO_PUBLIC_API_URL` and `EXPO_PUBLIC_INTEGRATION_API_URL` variables in `eas.json`. Never put private provider credentials in public Expo variables.

### Build and install

From `frontend/`, using an authorized Expo account:

```powershell
npm ci
npm run typecheck
npm test
npm run expo:check
npx expo-doctor
npx eas-cli@latest whoami
npx eas-cli@latest build --platform android --profile submission
```

The project is already linked to EAS. Do not initialize a new project or regenerate the Android signing key for a routine rebuild. Never commit keystores or signing credentials. Download the completed APK, install it on an authorized physical Android device, stop Metro, and verify standalone operation. Android may require permission to install APKs from the chosen source. No APK is generated by the backend container release workflow.

### Release artifact and verification

The corrected APK tested on 15 December 2026 is `Aplikasi_Release.apk` (98,523,433 bytes; 93.96 MiB). The operator supplied the following SHA-256:

```text
bafe041bedfb7d6a8ed05d6b4d27438ee6fb65211994c8f38ac4ef40e10931f9
```

Verify the downloaded file in PowerShell:

```powershell
$APK = "$HOME\Downloads\Aplikasi_Release.apk"
(Get-FileHash $APK -Algorithm SHA256).Hash.ToLowerInvariant()
```

The checksum identifies this tested artifact, not every future build of version `0.1.0`. The final [EAS build record](https://expo.dev/accounts/localloop-team/projects/localloop/builds/697d3315-900e-452b-9489-4f6eaf68c129) identifies build `697d3315-900e-452b-9489-4f6eaf68c129` at source commit [`a572ac04738578787aadf8a0d063143a1b55aff7`](https://github.com/aucloire/LocalLoop/commit/a572ac04738578787aadf8a0d063143a1b55aff7), Android version code `1`, Expo SDK `58.0.0`, and fingerprint `0a66c499311636b8e9a5bcae911c637f7c163bae`. The build completed on 15 December 2026 at 18:46:42 WIB (17 min 29 s). [Download the corrected APK from EAS](https://expo.dev/artifacts/eas/gWCqucwTqhI8BqxxhQf2B0oGiF0cYb4_-dNulyiDovg.apk). Verify the checksum after download; the long-term submission mirror has not yet been recorded. Keep APK binaries out of the Git tree. See the [Android release acceptance record](../docs/testing/README.md#android-release-regression--15-december-2026) for the reported device results.

The recorded APK source commit and the merged verification revision `9e852592842ae3cf153cbd23e4d2c0bcfef0fc0c` have identical application source and configuration blobs; their Git trees differ only in two Markdown files and seven APK evidence images. This source comparison does not establish that a fresh EAS build would produce byte-identical output.

### Session navigation

The release uses a stable JavaScript stack with screen-level session and role checks. `SessionLanding` renders Login, Participant Discover, Organizer Dashboard, or the connection recovery screen according to the verified session. Stale or unauthorized screens are not mounted; obsolete navigation history is reset with a complete navigator state. Backend authorization and SecureStore session persistence remain unchanged. Temporary runtime diagnostics are not included in the release.
