# Tasks

Work test-first: write each test, see it fail, then implement. The API and the app change in the same PR.

## 1. Preparation

- [x] 1.1 Archive the finished change `list-devices` in its own commit, because this change modifies its spec; verify `openspec/specs/devices/spec.md` exists and `openspec validate auto-refresh-devices --strict` passes
- [x] 1.2 Record the event stream decision as `docs/adr/0005-push-sidecar-events-over-server-sent-events.md` (design D1, D4) and add it to the index; verify the index links to it

## 2. Device tracking in the sidecar (`descpy-api/`)

- [x] 2.1 Add the message decoder and share line parsing with `parse_devices()` (design D2); verify tests with recorded output, `\r\n` and `\n`, an empty list, two messages in one chunk, messages split at every byte, and an invalid length
- [x] 2.2 Sort devices by serial in `list_devices()`; verify a test with two devices in the opposite order
- [x] 2.3 Give `fake_adb` a tracking mode (design D9); verify that a test can send two lists and end the process
- [x] 2.4 Add the tracker process (design D2); verify tests for a missing binary, no message within the time limit, an exit before the first message, an exit later, hidden window and closed `stdin`, and that closing ends the process
- [x] 2.5 Turn messages into device lists (design D3); verify tests that a short `offline` is skipped, steady changes aren't held back, an unchanged list isn't repeated, and a known name isn't looked up again until the device was not ready

## 3. API endpoint (`descpy-api/`)

- [x] 3.1 Add `GET /devices/events` (design D3); verify tests for the exact events, `502` and `503` without raw output, `403` for the web page cases with nothing started, and the OpenAPI documentation
- [x] 3.2 End streams on shutdown (design D4); verify tests against a real uvicorn server that a client leaving ends the tracker process, and that the server stops within a few seconds with a stream open, on Windows and Linux
- [x] 3.3 Add an `integration` test that reads the first event from the real adb; verify it passes locally without a device being required
- [x] 3.4 Document the endpoint in `descpy-api/README.md` and the root `README.md`, and the stream and shutdown rules in `AGENTS.md`; verify the documented `curl` command works as written

## 4. App device state (`descpy-app/`)

- [x] 4.1 Replace `fetchDevices()` with `watchDevices()` in `SidecarApi`, `HttpSidecarApi` and `FakeSidecarApi` (design D5); verify client tests for several events, events split across chunks, UTF-8 names split across chunks, comments, malformed events, an error status, a refused and a broken connection, silence, the end of the stream, and that canceling closes the connection before and after the headers
- [x] 4.2 Change `devicesProvider` to the reconnecting stream (design D6); verify provider tests for each cell of the table, the one-second delay, one health check per series of failures, and that disposing stops both the connection and the attempts
- [x] 4.3 Clear the selection (design D7); verify provider tests for unplugged, not ready, plugged in again, a failed list, and kept while reconnecting

## 5. App device views (`descpy-app/`)

- [x] 5.1 Update rows live, with a key per device (design D8); verify widget tests that a phone appears, disappears and becomes ready in place, that the last one leaves the empty state, and that another row keeps its launch result and selection
- [x] 5.2 Show "Reconnecting…"; verify widget tests that the list stays and refresh is enabled, that the hint disappears, that screen readers get it, and that refresh with the service down leads to the service-down view
- [x] 5.3 Retry a failed list without user action; verify a widget test that the message is replaced by the devices
- [x] 5.4 Verify with a widget test that the section with the hint works in a 240-pixel-wide window with 2x text
- [x] 5.5 Update `descpy-app/README.md` and the app notes in `AGENTS.md`; verify neither says that the list needs a manual refresh

## 6. Integration checks

- [x] 6.1 Run every CI command listed in `AGENTS.md` for both projects; verify all pass, and that `uv run pytest --cov=descpy_api` reports at least 80%
- [x] 6.2 Run the app against `fastapi dev` on Windows with a real phone: connect, disconnect, and reconnect it, and restart the sidecar while the app is open; verify the list follows within about a second, the hint appears and goes, saving a Python file still reloads the sidecar, and a running mirror isn't interrupted
  - Results (2026-12-19, Windows, phone over Wi-Fi adb):
    - The phone showed at start. After `adb disconnect` the empty state showed, and after `adb connect` the phone came back within about 1.5 s, without refresh.
    - Saving a Python file reloaded `fastapi dev` with the app's stream open. The app showed "Reconnecting…" with the list kept, then reconnected and the hint went.
    - Ctrl+C stopped the sidecar at once with the stream open. The hint stayed, with the list and an enabled refresh button, until the sidecar was started again, then went.
    - Not checked: a running mirror across a sidecar restart, and pressing refresh while the sidecar was down (covered by a widget test).
    - Reloads only work where uvicorn's Ctrl+C reaches the server, as in a real terminal. Started as a background process without a console, even a bare uvicorn app hangs on reload.
- [x] 6.3 Repeat with a stand-in adb for unauthorized to ready, several phones and the last one removed; verify no row flickers or moves
- [x] 6.4 With a USB phone, plug in, allow debugging and unplug; this needs the project owner. Record the results of 6.2 to 6.4 for the PR test plan
  - 6.2 to 6.4 were marked done by the project owner on 2026-12-22, without further recorded results.

## Workflow follow-up

- Set DESCPY-3 to Done in Notion after the PR is merged.
- Archive the change after review.
