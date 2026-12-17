# Tasks

Work test-first: write each test, see it fail, then implement. The API and the app change in the same PR.

## 1. API health endpoint (`descpy-api/`)

- [x] 1.1 Add `routers/health.py` with `GET /health`, the `HealthResponse` model and the healthy case, and register it in `main.py`; verify a `TestClient` test with a working fake executable gets exactly `{"healthy": true, "reason": null, "hint": null}`
- [x] 1.2 Map `ToolError` subclasses to reason and hint (design D3); verify tests get `200` and the texts from the spec for a missing binary, an unstartable binary, an invalid manifest, a non-zero exit and unrecognized output, and that a test fails for a `ToolError` subclass without text
- [x] 1.3 Verify with a test that the unhealthy bodies contain no tool name, path, exit status or tool output
- [x] 1.4 Log one warning with the technical cause (design D4); verify with `caplog` that it names the tool and the cause, and that a healthy check logs no warning
- [x] 1.5 Verify with a test that `/openapi.json` documents `GET /health` with `healthy`, `reason` and `hint`
- [x] 1.6 Add an `integration` test that expects `healthy: true` with the real scrcpy; verify it passes with scrcpy on `PATH`
- [x] 1.7 Document `GET /health` in `descpy-api/README.md` and in the API table of the root `README.md`, including where to find the technical cause; verify the documented `curl` command returns the documented body

## 2. App health state (`descpy-app/`)

- [x] 2.1 Add `HealthReport` and `fetchHealth()` to `SidecarApi`, `HttpSidecarApi` and `FakeSidecarApi`; verify client tests cover healthy, unhealthy, HTTP `500`, unreachable, and malformed bodies (not JSON, `healthy` missing or not a boolean, unhealthy without a reason or hint)
- [x] 2.2 Add `healthProvider` and `canMirrorProvider` in `core/health/`; verify provider tests show that `canMirrorProvider` is true only for a healthy result, and turns false when a later check fails after an earlier success

## 3. App health views (`descpy-app/`)

- [x] 3.1 Add the status colors and `HealthShell` with the header status, move the `Scaffold` and title out of `MirrorScreen`, and use the shell in `app.dart`; verify widget tests for "Checking…" and "Ready"
- [x] 3.2 Add the unhealthy banner, including the general text for an unusable answer; verify widget tests for an unhealthy report, HTTP `500` and a failing API provider, and that no raw error text is shown
- [x] 3.3 Add the service-down view; verify a widget test finds its message and Retry, and no status, banner or session action
- [x] 3.4 Connect Retry; verify widget tests that the view stays and Retry is disabled while checking, that a fixed problem leads to "Ready", and that a remaining problem leaves Retry usable
- [x] 3.5 Verify with widget tests that the banner and the service-down view work in a 240-pixel-wide window with 2x text, and that the banner is marked as a live region for screen readers

## 4. Session actions (`descpy-app/`)

- [x] 4.1 Disable "Open mirror" unless `canMirrorProvider` is true; verify widget tests for checking, healthy and unhealthy
- [x] 4.2 Check health again after a failed launch and clear the launch message when readiness changes (design D7); verify widget tests that a service that stops leads to the service-down view, that the old message is gone after recovery, that the error stays while still healthy, and that a readiness change during a launch throws nothing
- [x] 4.3 Remove `ScrcpyStatusCard`, `scrcpyVersionProvider` and `fetchScrcpyVersion()`, and move the client tests that used it to `fetchHealth()` or `openMirror()`; verify `flutter analyze` is clean and a search of `descpy-app/` finds none of the three names
- [x] 4.4 Update `descpy-app/README.md` and the status note in the root `README.md`, which describe the version card; verify neither still says that the app shows the scrcpy version

## 5. Integration checks

- [x] 5.1 Run every CI command listed in `AGENTS.md` for both projects; verify all pass, and that `uv run pytest --cov=descpy_api` reports at least 80%
- [x] 5.2 Run the app against `fastapi dev` on Windows and go through: healthy, manifest pointing to a missing file, service stopped, and Retry after fixing each; verify the views match the spec, the cause appears in the sidecar's terminal, and no console window flashes
- [x] 5.3 Open a mirror once with a real device, and try once without one; verify the status is "Ready" both times, and record both results for the PR test plan

## Workflow follow-up

- Set DESCPY-1 to Done in Notion after the PR is merged.
- Archive the change after review.
