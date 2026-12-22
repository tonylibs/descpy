Follow `docs/adr/0001`, `0004`, `0011` and `0012`. Write each test before the code it covers, and check that it fails without that code.

## 1. Sidecar output

- [x] 1.1 Add a test in `descpy-api/tests/test_entrypoint.py` that starts the entrypoint in a subprocess with piped output, requests a page, kills it, and finds the request line in the output. (It passes without a code change: Python's logging flushes after every line)

## 2. Configuration

- [x] 2.1 Extend `lib/core/config/app_config.dart` with the optional description of the sidecar to start (executable, leading arguments, log folder). Test the choice as a pure function: debug, profile, release, and release with `DESCPY_API_URL`; the executable path comes from the app's folder, not the working directory; the data folder follows `DESCPY_DATA_DIR`, then `%LOCALAPPDATA%\descpy`
- [x] 2.2 Choose the free port in `main()` and override `appConfigProvider` before `runApp`. Test that the chosen port can be bound and is on `127.0.0.1`

## 3. Sidecar process

- [x] 3.1 Add `test/support/fake_sidecar.dart` and a helper that compiles it once per test file with `dart compile exe` from the Flutter SDK. Modes: answer `/health` (healthy or unhealthy), answer after a delay, never answer, exit at once with output, exit after a delay
- [x] 3.2 Add `lib/core/sidecar/` with the `SidecarState` classes and `SidecarProcess`: start, readiness through `SidecarApi.fetchHealth()`, and the start failures. Test: ready, slow start, unhealthy still counts as started, missing executable, exit before ready, and timeout with the process gone afterwards
- [x] 3.3 Add restarts: three in a row, one second apart, on the same port, with the count starting over after one minute. Test with short limits: one crash recovers, repeated crashes end in `keptStopping`, a failed restart uses one up, a stable run resets the count, and a late exit of an old process changes nothing
- [x] 3.4 Add Retry and stop: start again after a failure with a full set of restarts, replace a process that hangs, and kill the process on dispose, also during the start and while waiting to restart. Test each, and check that no fake process is left
- [x] 3.5 Add the log file: raw output plus the app's own lines with times, and one previous log. Test: error output and exit code are logged, rotation keeps exactly two files, and an unwritable folder doesn't stop the start. Also test that a lot of output doesn't block the process

## 4. App state and UI

- [x] 4.1 Add `sidecarProvider`. It stays `SidecarRunning` when the app starts nothing. Add a fake notifier to `test/support/`
- [x] 4.2 Make `healthProvider` follow the sidecar state, add `isHealthyProvider`, and make `canMirrorProvider` also require a running sidecar. Test: no health request before running, the last value is kept during a restart, health is checked again after it, and a failed sidecar counts as unreachable
- [x] 4.3 Use `isHealthyProvider` for showing the mode section (`lib/app.dart`) and following devices (`devices_section.dart`), and update the comment on `devicesProvider`. Test that the list, the selected device and unsaved options survive a restart, that Run is disabled during it, and that refresh during a restart recovers by itself
- [x] 4.4 Add "Starting…" and "Reconnecting…" to `HealthStatusKind` and `HealthShell`. Test both headers, and that Starting shows no banner or error
- [x] 4.5 Add the three explanations to `ServiceDownView`, and make its Retry start the app's own sidecar again. Test each text, Retry after a failure, Retry with a hanging process, unchanged behavior when the app starts nothing, and a narrow window with 2x text

## 5. Windows runner (ADR-0012)

- [x] 5.1 In `windows/runner/`, create the kill-on-close job object and assign the app to it before the Flutter engine starts. On failure, write a debugger message and continue
- [x] 5.2 Add the single-instance check before it, compiled only for the `Release` configuration through a CMake definition. A second launch restores and focuses the first window and exits
- [x] 5.3 Build debug and release. Check that a debug build opens while a release app is open

## 6. Release packaging

- [x] 6.1 Add the app smoke test to `.github/scripts/package_windows_release.py`: start the staged `descpy_app.exe` with a temporary `DESCPY_DATA_DIR`, read the port from `logs/sidecar.log`, check `/health`, end only the app (once with a normal window close, once with a kill), and check that the port stops answering within ten seconds. Always clean up what is left, and include the log in failures
- [x] 6.2 Test it in `test_package_windows_release.py` with stand-in commands: it passes when the service stops, and fails when the service stays or never starts
- [x] 6.3 Remove "Start `sidecar\descpy-api.exe`" from the release notes text in `.github/workflows/release.yml`

## 7. Documentation

- [x] 7.1 Update `README.md`: opening the app is enough, where the logs are and that they can contain device serials, how to start `descpy-api.exe` by hand for scripts, and that a second launch shows the first window
- [x] 7.2 Update `descpy-app/README.md`: which builds start the sidecar, that `flutter run --release` needs `DESCPY_API_URL`, and what Retry does
- [x] 7.3 Update `AGENTS.md`: `lib/core/sidecar/`, `isHealthyProvider` and `canMirrorProvider`, the fixed port, the job object rule for programs opened from the app, and the app smoke test

## 8. Verification

- [x] 8.1 Run all CI checks listed in `AGENTS.md`, and check that coverage of the new Dart code is at least 80%
- [x] 8.2 Build the release app and the frozen sidecar, and run `package_windows_release.py` locally, including both smoke tests
- [x] 8.3 From the unzipped release, with a device: Mirror and Dex work, killing `descpy-api.exe` shows "Reconnecting…" and recovers while the mirror stays open, and closing the app closes the mirror
- [x] 8.4 From the unzipped release, without a device: the app becomes ready with no console window; a normal close, a Task Manager kill during the start, and a kill while running each leave no `descpy-api.exe`, `scrcpy.exe` or adb server that descpy started; an adb server that was already running stays
- [x] 8.5 From the unzipped release: kill `descpy-api.exe` until the app gives up, then Retry; rename `sidecar\` and check the message, restore it, then Retry; open the app a second time while it is minimized
- [x] 8.6 Run `openspec validate auto-start-stop-sidecar --type change --strict`
- [x] 8.7 Open a PR to `main` that says how a second launch behaves and lists the manual checks in its test plan. After the merge, run the release workflow with `draft=true`
