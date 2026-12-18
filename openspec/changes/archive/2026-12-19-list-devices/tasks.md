# Tasks

Work test-first: write each test, see it fail, then implement. The API and the app change in the same PR.

## 1. Preparation

- [x] 1.1 Archive the finished change `app-health-check` in its own commit, because this change modifies its spec; verify `openspec/specs/app-health/spec.md` exists and `openspec validate list-devices --strict` no longer reports a missing target spec

## 2. adb in the sidecar (`descpy-api/`)

- [x] 2.1 Extract `run_tool()` into `tools/process.py` and use it for the scrcpy version check (design D1); verify the existing scrcpy tests pass, with only the stderr assertion changed, and that a test shows stderr text is left out of the result
- [x] 2.2 Add `get_adb_version()`; verify tests for valid output, unrecognized output, a non-zero exit, a timeout and a binary that can't be started
- [x] 2.3 Add `parse_devices()` (design D2); verify tests for every adb state in the table, a USB line and a Wi-Fi line from real output, a serial with spaces, `\r\n` line ends, no devices, a missing header, and an unknown state that is skipped and logged
- [x] 2.4 Extend the `fake_executable` fixture so that its output can depend on the arguments, and add `list_devices()` with the name lookup (design D3); verify tests for the device's own name, the fallbacks for `null`, empty, failing and hanging lookups, two devices with different names, and that devices that aren't ready are not asked

## 3. API endpoints (`descpy-api/`)

- [x] 3.1 Move `reject_web_pages` to `routers/web_pages.py`; verify the existing POC tests pass unchanged
- [x] 3.2 Add `GET /devices` and register it (design D4); verify tests for the exact body with and without devices, `502` and `503` without raw output, `403` for the web page cases, and the OpenAPI documentation
- [x] 3.3 Check adb in `GET /health` (design D5); verify tests for adb missing from the manifest, adb failing, and no tool name in the body, and that a healthy check needs both tools
- [x] 3.4 Accept a serial in `POST /poc/mirror` and pass `ADB` to scrcpy (design D6, D7); verify tests for the exact arguments with and without a serial, an option-like serial, `422` for an empty serial, a NUL and an unknown field with nothing started, the child's `ADB` value, and `503` without adb
- [x] 3.5 Add `integration` tests for `GET /devices` and `GET /health` with the real tools and no device required; verify they pass locally and that the scrcpy release used by CI contains adb
- [x] 3.6 Document `GET /devices`, the serial and the `adb` manifest entry in `descpy-api/README.md` and the root `README.md`, and update the POC, web page and manifest notes in `AGENTS.md`; verify the documented `curl` commands work as written

## 4. App device state (`descpy-app/`)

- [x] 4.1 Add `Device` and `fetchDevices()`, and give `openMirror()` a serial, in `SidecarApi`, `HttpSidecarApi` and `FakeSidecarApi`; verify client tests for each state, an empty list, the posted JSON body, and malformed bodies (not JSON, no `devices`, a missing field, an unknown state)
- [x] 4.2 Add `devicesProvider` and `selectedDeviceProvider` (design D9, D10); verify provider tests that a failed load checks health once, that selecting replaces the earlier selection, and that a selected device that is gone or no longer ready is not selected

## 5. App device views (`descpy-app/`)

- [x] 5.1 Move `StatusColors` to `core/theme/`; verify `flutter analyze` and the health tests pass
- [x] 5.2 Add `DevicesSection` and `DeviceTile` and show them in `app.dart`; verify widget tests for each row of the table in design D9, the serial and hint texts, the state for screen readers, and that the empty state doesn't appear before the first load has finished
- [x] 5.3 Connect refresh; verify widget tests that the list stays and the button is disabled while loading, that a new phone appears, that a failure shows the general text without the raw error, that a stopped service leads to the service-down view, and that Retry loads the devices
- [x] 5.4 Add selection; verify widget tests by tap and by keyboard, that a device that isn't ready can't be selected, and the selected state for screen readers
- [x] 5.5 Replace `OpenMirrorButton` and `MirrorScreen` with a per-device `MirrorButton`, and move their tests; verify that the right serial is sent, only that row shows the result, devices that aren't ready have no button, and the readiness tests from `app-health` still hold
- [x] 5.6 Verify with a widget test that the section works in a 240-pixel-wide window with 2x text, long names and serials
- [x] 5.7 Update `descpy-app/README.md` and the status note and quick start in the root `README.md`; verify neither mentions "Open mirror"

## 6. Integration checks

- [x] 6.1 Run every CI command listed in `AGENTS.md` for both projects; verify all pass, and that `uv run pytest --cov=descpy_api` reports at least 80%
- [x] 6.2 Run the app against `fastapi dev` on Windows with a real device: list, select, mirror, and refresh while mirroring; verify the name is the phone's own, the mirror keeps running, and no console window flashes
- [x] 6.3 Repeat without a ready device: none attached, debugging not allowed yet, adb missing from the manifest, and the service stopped; verify the views match the spec, and record the results of 6.2 and 6.3 for the PR test plan

## Workflow follow-up

- Set DESCPY-2 to Done in Notion after the PR is merged.
- Archive the change after review.

## Results for the PR test plan

Windows 11, scrcpy 5.0, adb 37.0.1, on 2026-12-18.

With a real phone, connected over Wi-Fi, against `fastapi dev`:

- The list shows the phone's own name. Selecting it and mirroring it work.
- Refreshing twice while mirroring kept this mirror, and two others started outside descpy, running.
- Stopping the service and refreshing shows "descpy service isn't running".
- Not checked: whether a console window flashes when the sidecar runs without a console.

With a stand-in adb from a manifest, because no such phone was at hand:

- Ready, unauthorized and offline devices show their hints, and only the ready one has a Mirror button.
- No device shows the empty state. A missing adb shows the issue banner and disables refresh.

Found on the way, also without descpy: scrcpy 5.0 doesn't exit after "Server connection failed", for example when the phone is gone. Mirroring such a phone leaves a scrcpy process behind. The sessions API can't rely on exit code 1 until this is understood.
