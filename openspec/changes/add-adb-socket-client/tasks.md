Follow the in-force ADRs in `docs/adr/`, above all `0002` (processes in threads), `0005` (event streams), `0006` (layers), `0012` (the app's job object) and `0015` (this change). Write or update each test first and see it fail. All tests pass after each group.

## 1. AdGuard, before any code

- [x] 1.1 Ask the project owner to turn on "Filter localhost" in AdGuard, then open several hundred short connections to an adb server on a private port and count the resets. If more than a few in a hundred are reset, stop and go back to the design with the project owner. Record the result in `design.md` and in "Reset connections on Windows" in `descpy-api/README.md`. Done on 2026-12-23: none of 2,000 was reset, while 16 to 37 of 100 HTTP requests failed

## 2. Client

- [ ] 2.1 Add a fake adb server for tests: device lists, tracking, features, shell with and without exit status, `FAIL` before and after a first `OKAY`, resets, half answers and silence
- [ ] 2.2 Test and add `AdbServer` in `infrastructure/adb/server.py` for host services: message format, `ANDROID_ADB_SERVER_PORT`, time limits, unreadable answers, and fixed error texts without a serial or the server's message
- [ ] 2.3 Test and add starting the server: no server, a connection that isn't answered within half a second, a missing adb while a server runs, an adb that fails or hangs, and two requests at once
- [ ] 2.4 Test and add repeating a request once after a reset, and that it can be switched off
- [ ] 2.5 Test and add shell commands: `shell,v2` with its exit status and separate error output, `shell` for phones without it, a phone that isn't attached, and closing the connection when cancelled
- [ ] 2.6 Test and add following a service: data split anywhere, a server that stops, and closing while waiting. Test it on the selector and the proactor event loop on Windows, and look into the `WinError 10022` that asyncio logs on the proactor loop

## 3. Move the calls

- [ ] 3.1 Let `fake_adb` start the fake server and keep its arguments. The fake program answers `version` and `start-server`
- [ ] 3.2 Build `AdbServer` in `api/deps.py`, and use it for the device list, the name and the Android version, including Camera's check
- [ ] 3.3 Use it for sleeping apps and for the wait in `ScrcpyAdapter`. scrcpy still gets the same `ADB` and environment
- [ ] 3.4 Use it in `DeviceTracker`, with `adb start-server` before following. Keep settling, order, repeats and the end of `DeviceFeed` as they are
- [ ] 3.5 Update `tests/test_shutdown.py`: leaving closes the connection and leaves the server running, and an open stream doesn't keep the sidecar from stopping
- [ ] 3.6 Remove what nothing uses any more, such as the `\r\n` handling of `TrackDecoder`, after checking that no other caller is left. Keep `ProcessRunner.stream`: `run_bounded` reads app icons with it

## 4. Real adb

- [ ] 4.1 Add integration tests for each service in use, on a private port with `ADB_MDNS_AUTO_CONNECT=0`, and compare the device list with that of the adb program
- [ ] 4.2 Run the frozen build and its smoke test: the app's adb server still ends with the app. If AdGuard's "Filter localhost" is on, also list devices several hundred times with the frozen sidecar

## 5. Documentation

- [ ] 5.1 Update `AGENTS.md`, `descpy-api/ARCHITECTURE.md` and `descpy-api/README.md`: when to use `AdbServer` and when `ProcessRunner`, and which port is used

## 6. Verification

- [ ] 6.1 Run all checks that `AGENTS.md` lists
- [ ] 6.2 With a phone over Wi-Fi: open the app, turn wireless debugging off and on, and check the list, the name and the version. Open Mirror twice quickly, an app, and Camera
- [ ] 6.3 With the app open, run `adb kill-server`. The list shows "Reconnecting…" and comes back by itself. This ends open mirrors, so close them first
- [ ] 6.4 Without a phone: the empty state is shown
- [ ] 6.5 Run `openspec validate add-adb-socket-client --type change --strict`
