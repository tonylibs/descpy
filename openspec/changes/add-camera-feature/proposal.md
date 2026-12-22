## Why

A phone usually has a better camera than a PC, and the pinned scrcpy 5.0 can already show it, but descpy offers only Mirror and Dex. Camera was approved as a third core feature on 2026-12-22: pick a camera and a few options, press **Open camera**, and see the live picture in its own window.

This change implements [DESCPY-20](https://app.notion.com/p/43e2f73e4fd981f39a82fa76e687225c).

## What Changes

- Add **Camera** as a built-in feature next to Mirror and Dex, built the same way (ADR-0009, ADR-0010). Its settings are camera (back or front), quality (720p, 1080p or 1440p, always 16:9), rotation (0°, 90°, 180° or 270°) and phone microphone (off by default).
- Add `GET /camera/settings` and `POST /camera/run`. The last-used settings are stored in SQLite and pre-filled.
- Unlike Mirror and Dex, `POST /camera/run` watches scrcpy for a short time after starting it, and reports a camera that didn't open in plain language. The app shows the message with Retry.
- Report each ready device's Android version in `GET /devices` and `GET /devices/events`. The app shows Camera as unavailable, with the reason, for a phone older than Android 12, and the sidecar refuses to open Camera on it.
- Add a Camera screen to the app, with hints for the zoom and flashlight shortcuts of the camera window, and a note on using the picture in video calls through OBS.
- Add a camera source and a video orientation to the grouped scrcpy `Profiler`.
- Move the device list and the device events behind use cases. `descpy-api/ARCHITECTURE.md` asks for this when that feature next changes. Apart from the new Android version, their behavior stays the same.

Out of scope: frame rate, exact camera sizes and high-speed mode (phones often report these wrongly), a choice between several back cameras, a window mode for Camera, showing up as a webcam in Windows, tracking or stopping sessions (DESCPY-8), and watching for failed launches of Mirror and Dex.

## Capabilities

### New Capabilities

- `camera`: Built-in Camera feature: typed settings, `GET /camera/settings` and `POST /camera/run`, the Android version check, reporting a camera that can't be opened, remembering the last-used settings, and the Camera screen in the app.

### Modified Capabilities

- `devices`: Each device also has its Android version and API level.
- `mirror`: The app presents three built-in modes instead of two.
- `scrcpy-settings`: The Profiler gets a `camera` group (facing and aspect ratio), which excludes both display groups, and an `orientation` field in the `video` group.
- `api-architecture`: The default compiler chain includes the new group, so it has seven.

## Impact

- **Sidecar**: new `camera` packages in `domain/`, `application/` and `infrastructure/repositories/`, a router and schemas, and migration `0003` (`camera_settings`). A watched launch in `ProcessRunner` and `ScrcpyAdapter`. An Android version lookup in the adb adapter. New ports and use cases for listing and following devices. A new domain error, answered with `409`.
- **App**: new `lib/features/camera/`, `CameraSettings` and two methods in the API client, Android version fields in `Device`, texts and Retry in `LaunchBar`, and a third mode card in `app.dart`.
- **API**: two new endpoints that reject web pages. `android_version` and `api_level` are added to each device, which existing clients can ignore. No breaking changes.
- **Dependencies**: none.
- **Docs**: the three READMEs, `descpy-api/ARCHITECTURE.md` and `AGENTS.md`.
- **Overlap**: open PR [tonylibs/descpy#22](https://github.com/tonylibs/descpy/pull/22) changes `app.dart`, `device_providers.dart` and other requirements of `devices`. The edits are small and touch different requirements, so either can merge first.
