## Context

Mirror and Dex are dedicated features with typed settings, one SQLite table each, `/settings` and `/run` endpoints, and a module in the app (ADR-0009). Their settings build a grouped `Profiler`, which compiles to `ScrcpyOptions` (ADR-0010). Camera follows the same path. Three things don't exist yet:

- **Seeing a failed launch.** `ScrcpyLauncher.launch` starts scrcpy, discards its output and returns. A camera often fails after that: another app uses it, or the phone refuses the quality.
- **The Android version.** The sidecar never reads it. `Device` has a name, serial and state.
- **A camera source in the Profiler.** It knows displays only. `ScrcpyOptions` already has every camera option.

These facts come from the scrcpy v5.0 source and from tests on 2026-12-22:

| Fact | Source |
|---|---|
| The server refuses camera capture below API level 31, before it connects. | `Server.java` |
| In camera mode with control on, scrcpy disables keyboard, mouse and gamepad input to the phone. Zoom and torch still need control. | `cli.c`, `input_manager.c` |
| MOD+T turns the torch on and MOD+Shift+T turns it off. MOD is left Alt or left Super. | `shortcuts.md`, `input_manager.c` |
| If encoding fails before the first frame, scrcpy retries with smaller sizes by itself. | `SurfaceEncoder.java` |
| A camera that can't be opened ends scrcpy after 2.6 to 6.8 seconds (12 runs), with exit code 1 or 2 for the same cause. | Android 16 emulator, with a camera id that doesn't exist and with an impossible size |
| `--max-size` picks the greatest width, then the greatest height. By the sizes they list, 1920 gives 1920x1440 (4:3) on a Galaxy S25 Ultra and on the emulator's front camera, not 1920x1080. | `CameraCapture.java`, `--list-camera-sizes` |
| `--camera-ar=16:9` keeps only sizes within 10% of 16:9, then picks the greatest width, then the closest ratio. The main back and front cameras of the Galaxy then give exactly 1280x720, 1920x1080 and 2560x1440. If no size matches, the camera doesn't open. | `CameraCapture.java`, `--list-camera-sizes` |
| On a Galaxy S25 Ultra (Android 17, over Wi-Fi), the back and front cameras open at exactly 1280x720, 1920x1080 and 2560x1440, 1.4 to 2.1 seconds after the request. While its camera app is open, opening fails after about 1.2 seconds. | Test by hand on 2026-12-23 |

## Goals / Non-Goals

**Goals:**
- Camera in the sidecar and the app, structured like Mirror and Dex.
- A plain-language message when the camera doesn't open, and when the phone is too old.
- Device list and device events behind use cases, as `ARCHITECTURE.md` asks when that feature changes.

**Non-Goals:**
- Sessions: a list of running cameras, stopping one from the app, or noticing a failure later than 10 seconds (DESCPY-8).
- Watching Mirror and Dex launches. They keep `launch` and their behavior.
- Telling causes of a failure apart. Exit codes don't allow it, and ADR-0003 rules out reading the log.
- Frame rate, exact sizes, high speed, picking one of several back cameras, and a window mode.

## Decisions

### 1. Watch scrcpy for 10 seconds, and treat an early failure as "couldn't be opened"

`ScrcpyLauncher` gets a second method, `launch_watched(options)`. It returns when scrcpy has run for 10 seconds or has ended with code 0, and raises `ToolExecutionError` when it ends with another code before that.

`ProcessRunner.launch` starts a daemon thread that waits for the process, so that it isn't left a zombie. The watched variant uses the same thread to pass the exit code to the event loop with `call_soon_threadsafe`, as `OutputStream` does. The request awaits that result with a timeout. No worker thread of the pool is blocked, and the process keeps running after the timeout.

- **Why 10 seconds**: the slowest failure took 6.8 seconds. The constant is in `ScrcpyAdapter`, next to the other limits.
- **Why exit codes only**: ADR-0003 makes them the source of a session's state, and allows only one log line as an exception. Codes 1 and 2 are treated alike, because the same failure gives either.
- **The price**: on success, "Opening camera…" stays for 10 seconds although the camera window is already open. The user is looking at that window, and Mirror, Dex and the form stay usable. `202` stays honest: no failure was seen.

Alternatives considered:
- *Read `INFO: Texture:` from the log as proof of a first frame.* It would end the wait early, but breaks ADR-0003 and depends on wording of scrcpy. The sessions API has to solve positive evidence for all features.
- *Respond `202` at once and push the failure as an event.* That is the sessions API. Building a part of it for one feature would have to be redone.
- *Watch for 5 seconds.* It would have missed 3 of the 12 failures.

### 2. Read the version in the device list, and again before opening

The adb adapter reads `getprop ro.build.version.sdk` and `ro.build.version.release` in one `adb shell` call, with a two-second limit. It runs in parallel with the name lookup but as its own call, so that one failing doesn't lose the other, and listing takes no longer than before. `DeviceFeed` remembers the version with the name, so that it is read once per connection.

`Device` gets `android: AndroidVersion | None`, a value with `release` and `api_level`. The API reports two flat fields, `android_version` and `api_level`. The level decides, because it is what scrcpy checks. The release is for texts, because users know "Android 11", not 30.

`RunCamera` reads the version again through a port, `AndroidVersionReader`. The API also serves scripts, which may never have listed devices. This is also the check that the device is attached, which ADR-0003 asks for before starting scrcpy. A version that can't be read there means that the phone doesn't answer, so nothing is started.

Alternative considered: *a `supports_camera` flag instead of the version.* It would hide the reason that the app has to show, and the task asks for the version.

### 3. The sidecar writes the messages, and the app shows them

The app shows the `detail` of an error as it is. `RunCamera` therefore replaces the technical error of the adapter by a plain sentence, and logs the original. Errors map as follows:

| Case | Error | Status |
|---|---|---|
| Android too old | new `UnsupportedDeviceError` in `domain/errors.py` | `409` |
| Phone doesn't answer | `ToolExecutionError` with Camera's text | `502` |
| Camera doesn't open | `ToolExecutionError` with Camera's text | `502` |
| scrcpy or adb missing | `ToolUnavailableError`, unchanged | `503` |

`409` separates "this phone can't" from "try again". `UnsupportedDeviceError` is not a `ToolError`, because no tool failed. It is added to `_STATUS_BY_ERROR`.

The limits have to fit into each other: two seconds for the version plus 10 for watching. The API client's limit is 10 seconds, so `runCamera` gets its own limit of 20.

### 4. A `camera` group in the Profiler

`camera` becomes the seventh group, with the fields `facing` and `aspect_ratio`. Its presence selects the camera as video source, as `virtual_display` selects a new display. At most one of `display`, `virtual_display` and `camera` may be set, because scrcpy rejects a display id with a camera. `orientation` goes to the `video` group, because it applies to every source.

Camera's settings then become:

| Setting | Profiler | Flag |
|---|---|---|
| `facing` | `camera.facing` | `--video-source=camera --camera-facing=…` |
| `quality` | `video.max_size` 1280, 1920 or 2560 | `--max-size=…` |
| (fixed) | `camera.aspect_ratio` `"16:9"` | `--camera-ar=16:9` |
| `rotation` | `video.orientation` | `--orientation=…`, also for 0 |
| `microphone` | `audio.enabled` | `--no-audio` when off |

The task maps quality to `--max-size` only. The project owner decided on 2026-12-22 to always ask for 16:9 too, because "1080p" would otherwise be 1920x1440 on common phones. The picture then shows less at the top and bottom than a 4:3 one. This stays clear of exact sizes (`--camera-size`), which the task rules out: scrcpy still chooses among the sizes that the phone lists.

Alternative considered: *a `source` field in `video`.* Then `facing` could be set without a camera source, and each combination would need its own check.

### 5. Storage: table `camera_settings`, migration `0003`

One row with `facing`, `quality` (text), `rotation` (integer) and `microphone` (boolean), like the tables of migration `0002`. `rotation` is an `IntEnum`, so `enum_or_default` is widened from `StrEnum` to any enum. It must not take the boolean `True` for a number.

### 6. Device list and events behind use cases

`domain/devices/ports.py` gets `DeviceLister` and `DeviceFollower`, and `application/devices/` gets `ListDevices` and `FollowDevices`. An adb adapter class implements both ports and `AndroidVersionReader`, on top of the existing functions. The router no longer imports infrastructure. This comes first and changes no behavior, so that the existing tests prove it. Health keeps its exception.

### 7. App

- `Device` parses both new fields as nullable, and as `null` when they are missing. `isTooOldForCamera` is true only for a known level below 31.
- `lib/features/camera/` has the providers, the form and the run section, like Dex, plus a small widget for the hints. A provider gives the reason why Camera is unavailable. The mode card and the run section both use it.
- All four settings use `ChoiceGroup`, as in Mirror and Dex. The sketch in the task shows drop-downs, but the app has none, and with at most four values every choice fits on screen.
- `LaunchBar` gets optional texts for its button and its results, and an optional Retry button after a failure. The defaults keep Mirror and Dex as they are.
- With three modes, the cards are side by side when each fits, and otherwise stacked. Two columns would leave one card alone in the second row. A mode that isn't available passes no `onSelect` to `SelectableRow`, which already has a disabled look, and shows the reason instead of its description.
- The hints name the key "left Alt". "MOD" is scrcpy's own word. They also give the shortcut for turning the flashlight off, which the task doesn't mention.

## Risks / Trade-offs

- **A failure after 10 seconds goes unnoticed**, for example on a slow wireless connection. → The user sees no window and can try again, as with Mirror today. The sessions API will cover it.
- **A quality is an upper limit.** A camera without a 2560x1440 size gives a smaller picture for "1440p", as the emulator's cameras do. → Accepted: the window opens with the best size that the phone has.
- **A camera without a 16:9 size can't be opened.** → Rare for a main camera. The user sees the general failure message, but a lower quality doesn't help then. If the test by hand finds such a phone, reconsider the fixed ratio.
- **Stopping the sidecar while a camera is being opened takes up to 10 seconds**, because uvicorn waits for the open request. → Accepted: it is rare and bounded.
- **The phone may stop the camera when its screen turns off.** → The Galaxy doesn't: the picture keeps moving, and Camera even opens with the screen off. Camera therefore doesn't set `--stay-awake`.
- **Another app can take the camera away.** Opening the Galaxy's camera app ends an open camera window after a few seconds, and the app doesn't notice. → The sessions API will cover it.
- **Face unlock uses the camera too.** Opening Camera just after waking the locked Galaxy fails. → Trying again some seconds later works, and the message suggests it.
- **Front cameras usually have no flashlight.** → The shortcut does nothing with the front camera of the Galaxy, and the camera stays open. The hints don't depend on the chosen camera.
- **More adb calls**: one more per device that becomes ready. → It is as cheap as the name lookup and is remembered.
- **PR [tonylibs/descpy#22](https://github.com/tonylibs/descpy/pull/22) is open** and renames a provider that `app.dart` uses. → Whoever merges second resolves a few lines. No spec requirement is changed by both.

## Migration Plan

Migration `0003` only adds a table, and runs on first use. An older descpy refuses a database from a newer version (ADR-0007), so going back needs a copy of the file from before the update. The sidecar and the app ship together. An app without this change ignores the new device fields.

## Open Questions

None.

No in-force ADR needs to be revisited.
