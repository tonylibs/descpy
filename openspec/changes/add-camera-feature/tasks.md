Follow the in-force ADRs in `docs/adr/`, above all `0003` (exit codes, `SCRCPY_ENV`), `0006` (layers), `0007` (storage), `0009` (dedicated features) and `0010` (Profiler). Write or update each test first and see it fail. The sidecar and the app change in the same PR.

## 1. Sidecar: device list and events behind use cases (no behavior change)

- [x] 1.1 Add `DeviceLister` and `DeviceFollower` to `domain/devices/ports.py`, and `ListDevices` and `FollowDevices` to `application/devices/`, with use case tests on in-memory fakes
- [x] 1.2 Add an adapter class in `infrastructure/adb/` that implements both ports on top of the existing functions, add its providers to `api/deps.py`, and let `api/routers/devices.py` use only the use cases. Keep `open_device_feed`'s order: failures answer `503`/`502` before the stream starts
- [x] 1.3 Confirm that `test_devices.py`, `test_adb.py`, `test_adb_tracker.py`, `test_shutdown.py` and `test_architecture.py` pass with their assertions unchanged

## 2. Sidecar: Android version of each device

- [x] 2.1 Add `AndroidVersion` (`release`, `api_level`) and `Device.android` (optional) to `domain/devices/entities.py`
- [x] 2.2 Extend the `fake_adb` fixture with a version reply per serial. Test the lookup in `test_adb.py`: normal output, unreadable output, non-zero exit, a hang past two seconds, a device that isn't ready (no lookup), and one of name and version failing without losing the other
- [x] 2.3 Read both properties in one `adb shell` call, in parallel with the name lookup, with its own two-second limit
- [x] 2.4 Remember the version per connection in `DeviceFeed`, like the name. Test that it is read once per connection and again after a reconnect
- [x] 2.5 Add `android_version` and `api_level` (both nullable) to the device schema, and test them in `GET /devices` and in the events

## 3. Sidecar: camera source in the Profiler

- [x] 3.1 Extend `test_scrcpy_profiler.py` with the scenarios of the `scrcpy-settings` and `api-architecture` deltas: camera with and without `facing` and `aspect_ratio`, `orientation` including `0`, each pair of `display`, `virtual_display` and `camera` rejected, JSON round trip, and the seven groups with their fields
- [x] 3.2 Add `domain/scrcpy/profiler/camera.py` (`CameraConfig`, `CameraBuilder`, `CameraOptionsDecorator`), the `camera` group name, the `Profiler` field and builder method, the exclusivity check, and the decorator in `build_options_compiler()`
- [x] 3.3 Add `orientation` to the `video` config, builder and decorator

## 4. Sidecar: Camera domain and storage

- [x] 4.1 Add `domain/camera/entities.py` with `CameraFacing`, `CameraQuality`, `CameraRotation` (`IntEnum`), `CameraSettings` (defaults, `to_profiler()`, `from_stored()`) and `MIN_CAMERA_API_LEVEL = 31`, and `domain/camera/ports.py` with `CameraSettingsStore` and `AndroidVersionReader`
- [x] 4.2 Test every combination of the four settings for its exact flags, including `--camera-ar=16:9` every time, and that `--no-control`, `--camera-id`, `--camera-size`, `--camera-fps` and `--camera-high-speed` never appear
- [x] 4.3 Widen `enum_or_default` to integer enums. Test that `True`, `45`, `"90"` and `None` fall back to the default, and that Mirror and Dex behave as before
- [x] 4.4 Add the model and `CameraSettingsRepository` in `infrastructure/repositories/camera/`, and the hand-written migration `0003_camera_settings.py`. Leave `0001` and `0002` as they are
- [x] 4.5 Extend `test_settings_repositories.py`: defaults when empty, saved across a new `SqliteBase`, independence from Mirror and Dex, fallback per field, and an upgrade from `0002` that keeps the saved Mirror and Dex settings. `test_shipped_migrations_match_the_models` passes

## 5. Sidecar: watched launch and Camera endpoints

- [x] 5.1 Test a watched launch in `test_process.py` with fake executables and a short limit: early exit with `0`, `1` and `2` reported at once, still running at the limit (and alive afterwards), tool missing, a cancelled request leaving the process running, and no zombie on POSIX
- [x] 5.2 Add the watched launch to `ProcessRunner`: the daemon thread that waits for the process passes the exit code to the event loop with `call_soon_threadsafe`. Use no `asyncio.create_subprocess_exec` and no waiting thread from the pool
- [x] 5.3 Add `launch_watched` to `ScrcpyLauncher` and `ScrcpyAdapter`, with a 10-second constant that tests can shorten, `SCRCPY_ENV` and the sidecar's `ADB`. A code other than `0` is logged and raises `ToolExecutionError`
- [x] 5.4 Add `UnsupportedDeviceError` to `domain/errors.py`, and map it to `409` in `api/errors.py`
- [x] 5.5 Add `application/camera/` with `GetCameraSettings` and `RunCamera`: read the version, refuse below 31, launch watched, then save. Log a `StorageError` without failing the request. Test the order, each message of the spec word for word, and that no failure saves anything
- [x] 5.6 Add `api/schemas/camera.py` (`extra="forbid"`, `DeviceSerial`, `StrictBool`; `rotation` accepts only the four integers, not `true` or `"90"`), `api/routers/camera.py` behind `reject_web_pages`, the providers, and the router in `main.py`
- [x] 5.7 Add `tests/test_camera_api.py` for all API scenarios of the `camera` spec, with fake executables: exact arguments, odd serials such as `--record=x.mp4`, `403`, `409`, `422`, `502` and `503` without tool output, persistence, and the OpenAPI schema

## 6. App: API client and shared widgets

- [x] 6.1 Add `androidVersion`, `apiLevel` and `isTooOldForCamera` to `Device`, and parse both fields as null when missing. Test levels 30 and 31, null, missing, and a wrong type (a `SidecarException`)
- [x] 6.2 Add `lib/core/api/camera_settings.dart` and `fetchCameraSettings` and `runCamera` to `SidecarApi`, `HttpSidecarApi` and `FakeSidecarApi`. `runCamera` has its own 20-second limit. Test malformed responses, that the `detail` of `409` and `502` becomes the message, and that an answer after 12 seconds is accepted while other calls keep their limit
- [x] 6.3 Give `LaunchBar` optional texts for its action, progress and success, and an optional Retry button after a failure. The existing Mirror and Dex tests pass unchanged

## 7. App: Camera screen

- [x] 7.1 Add `lib/features/camera/camera_providers.dart`: settings, a draft that survives switching modes, the reason why Camera is unavailable, and the launch notifier, following the notifier rules in `AGENTS.md` (`ref.read` inside `AsyncValue.guard`, `final ref = this.ref` before an `await`)
- [x] 7.2 Add the options section with four `ChoiceGroup`s, including loading and failed states, and the hints section with the shortcuts and the OBS note, using tokens only
- [x] 7.3 Add the run section with **Open camera**, its disabled reasons, "Opening camera…", "Camera was opened.", and the failure message with Retry. A failure invalidates `healthProvider`
- [x] 7.4 Add `AppMode.camera` and the third card to `lib/app.dart`. The cards are side by side when all three fit, and otherwise stacked. For a device that is too old, the card shows the reason and can't be selected
- [x] 7.5 Add `test/features/camera/camera_test.dart` for all app scenarios of the `camera` and `mirror` deltas, including keyboard activation, an unknown version, switching to an older device while Camera is selected, Retry using the edited settings, results cleared on mode, device and readiness changes, semantics of the hints, and a narrow window with 2x text

## 8. Documentation

- [x] 8.1 Update `README.md` (features and endpoints), `descpy-api/README.md` (Camera, the 10-second wait and what `202` means, `409`, the new device fields) and `descpy-app/README.md`
- [x] 8.2 Update `descpy-api/ARCHITECTURE.md` (Camera, the seven groups, watched launch, and health as the only exception) and `AGENTS.md` (Camera endpoints and table, the web page rule, watched launch, `lib/features/camera/`, and that devices no longer call infrastructure directly)

## 9. Verification

- [x] 9.1 Run all CI checks listed in `AGENTS.md` for the repository root, `descpy-api/` and `descpy-app/`, with at least 80% coverage of the new code
- [x] 9.2 Break the implementation behind each new kind of test once, and confirm that the test fails
- [x] 9.3 Try it by hand on an emulator with Android 12 or later: open the back and front camera, each quality, each rotation, microphone on and off, and compare the window with the settings. Restart the sidecar and the app, and confirm that the settings are pre-filled. Confirm that Mirror and Dex still start
- [x] 9.4 Try it by hand on a real phone, only after the project owner has named the phone and agreed: back and front camera, each quality, microphone on and off, zoom, and flashlight on and off (also with the front camera). Open Camera while the phone's camera app is in use, and turn the phone's screen off while the camera is open. Confirm that the picture is 16:9, and note its size for each quality, and how long opening and failing take
- [x] 9.5 Try it by hand with an Android 11 phone or emulator: Camera is unavailable with the reason, and `POST /camera/run` answers `409`. Done with a stand-in, which the project owner accepted on 2026-12-23: an Android 16 emulator behind an adb wrapper that reports Android 11
- [x] 9.6 Try it by hand with no device attached, and with the sidecar stopped
- [x] 9.7 If opening or failing took longer than 10 seconds in 9.4, adjust the limits, the specs and `design.md` before merging
- [x] 9.8 Run `openspec validate add-camera-feature --type change --strict` before archiving. List the checks by hand in the PR test plan
