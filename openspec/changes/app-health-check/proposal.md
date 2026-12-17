# Proposal

## Why

Users can't tell whether descpy is ready to mirror. The app shows raw messages such as `scrcpy unavailable: binary not found on PATH`, which name internal tools and don't say what to do, and the mirror button stays enabled when it can't work. This is the first task in the plan (DESCPY-1, UC1 "Check my setup"), and the device, template and session screens need the same readiness signal.

## What Changes

- **API**: add `GET /health`. It returns an overall `healthy` flag and, when unhealthy, a user-friendly `reason` and `hint`. The response never names internal tools or includes paths. Technical details are logged by the sidecar.
- **App header**: show a status next to the app name: "Ready" when healthy, "Issue" when not, "Checking…" during the first check.
- **App, unhealthy**: show a banner with the reason, the hint and a Retry button, and disable session actions.
- **App, service down**: replace the page content with "descpy service isn't running" and a Retry button.
- **App, re-check**: check at startup, on Retry, and after a session action fails, so that "Ready" doesn't stay on screen once it is wrong. There is no background polling.
- **App, removal**: remove the scrcpy version card from the proof-of-concept screen, because it shows the tool name and raw errors. `GET /scrcpy/version` stays in the API for scripts and diagnostics.

Differences from the Notion wireframes:

- The hint says to reinstall descpy and leaves out "or check Settings", because no Settings screen exists or is planned yet.
- The "missing" reason reads "A required component is missing or damaged.", because the same failure also covers a file that exists but can't be started.
- "Session actions" means the existing "Open mirror" button. The "Start mirror" button and the Devices and Templates sections belong to later tasks.

Out of scope:

- Checking adb. The sidecar can't locate adb yet, so that check belongs with "List devices" (DESCPY-2).
- Starting or restarting the sidecar from the app (DESCPY-14). Retry only checks again.
- Checking whether a device is connected, and comparing the scrcpy version with the pinned one.

## Capabilities

### New Capabilities
- `app-health`: whether descpy is ready to mirror, how the API reports it, and how the app shows it and limits session actions.

### Modified Capabilities
<!-- None: `bundled-tools` keeps its behavior; the health check reuses it. -->

## Impact

- **API code**: a new router and its registration in `main.py`. Tool resolution and the version check are reused unchanged.
- **API contract**: one new endpoint, and no breaking changes.
- **App code**: a health call in the sidecar client, shared health state in `core/`, a new `features/health/` folder, and changes to `app.dart` and the mirror feature. The version card, its provider and its client method are removed.
- **Dependencies**: none added.
- **Docs**: the root, `descpy-api` and `descpy-app` READMEs.
