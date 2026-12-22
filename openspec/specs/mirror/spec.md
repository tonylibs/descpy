# mirror Specification

## Purpose

Lets users and API clients show a device's screen in a window with typed settings, which are remembered for the next time.

## Requirements

### Requirement: Read the last-used Mirror settings
The API SHALL expose `GET /mirror/settings`, responding `200` with `display_id` (non-negative int), `quality` (`"best"`, `"balanced"`, `"low"`), `audio` (boolean), `phone_screen` (`"on"`, `"off"`), and `window_mode` (`"normal"`, `"always_on_top"`, `"fullscreen"`). On first use it SHALL return defaults (`0`, `balanced`, `true`, `on`, `normal`). It SHALL NOT contact a device, and SHALL respond `503` with a fixed `detail` if storage cannot be read.

#### Scenario: First use
- **GIVEN** Mirror has never been run before
- **WHEN** a client calls `GET /mirror/settings`
- **THEN** the API responds `200` with `{"display_id": 0, "quality": "balanced", "audio": true, "phone_screen": "on", "window_mode": "normal"}`

#### Scenario: No device attached
- **GIVEN** no device is attached
- **WHEN** a client calls `GET /mirror/settings`
- **THEN** the API responds `200` with the saved or default Mirror settings

#### Scenario: Storage unavailable
- **GIVEN** the SQLite database cannot be opened or read
- **WHEN** a client calls `GET /mirror/settings`
- **THEN** the API responds `503` with `{"detail": "storage unavailable"}`

### Requirement: Run Mirror on a device
The API SHALL expose `POST /mirror/run`, taking a JSON body with a required device `serial` and optional typed Mirror settings (`display_id`, `quality`, `audio`, `phone_screen`, `window_mode`). Omitted settings SHALL use their defaults. Unknown fields and raw scrcpy flags SHALL be rejected with `422`. It SHALL start scrcpy for that device only and respond `202` without waiting; `202` means started, not mirrored. If scrcpy or adb cannot be found or started, it SHALL respond `503`.

#### Scenario: Run with defaults
- **WHEN** a client posts `{"serial": "1A2B3C4D"}` to `/mirror/run`
- **THEN** the API responds `202`, and scrcpy starts for `1A2B3C4D` with `--display-id=0`, `--max-fps=60.0`, `--max-size=1600`, `--video-bit-rate=8M`, and `--stay-awake`

#### Scenario: Invalid setting or unknown field
- **WHEN** a client posts an invalid quality, a negative `display_id`, an unknown field, an empty serial, a serial containing a NUL character, or no serial to `/mirror/run`
- **THEN** the API responds `422`, nothing is started, and saved Mirror settings do not change

#### Scenario: Serial that looks like an option
- **WHEN** a client posts `{"serial": "--record=x.mp4"}` to `/mirror/run`
- **THEN** the value is passed only as `--serial=--record=x.mp4`, and nothing is recorded

#### Scenario: Tool missing
- **WHEN** a client posts to `/mirror/run` and scrcpy or adb cannot be found
- **THEN** the API responds `503` with a `detail` message that contains no tool output

### Requirement: Map Mirror settings to scrcpy flags
Mirror SHALL only set the scrcpy flags defined for each setting, SHALL always allow device control, and SHALL never set `--no-control`, `--start-app`, or `--no-vd-system-decorations`.

#### Scenario: Display id
- **WHEN** Mirror runs with `display_id: 2`
- **THEN** scrcpy starts with `--display-id=2`

#### Scenario: Quality
- **WHEN** Mirror runs with `quality` set to `"best"`, `"balanced"`, or `"low"`
- **THEN** scrcpy starts with `--video-bit-rate=16M`, with `--max-fps=60.0 --max-size=1600 --video-bit-rate=8M`, or with `--max-fps=30.0 --max-size=1024 --video-bit-rate=2M`

#### Scenario: Audio
- **WHEN** Mirror runs with `audio: true` or `audio: false`
- **THEN** scrcpy starts without an audio flag, or with `--no-audio`

#### Scenario: Phone screen
- **WHEN** Mirror runs with `phone_screen: "on"` or `phone_screen: "off"`
- **THEN** scrcpy starts with `--stay-awake`, or with `--stay-awake --turn-screen-off`

#### Scenario: Window mode
- **WHEN** Mirror runs with `window_mode` set to `"normal"`, `"always_on_top"`, or `"fullscreen"`
- **THEN** scrcpy starts without a window flag, with `--always-on-top`, or with `--fullscreen`

### Requirement: Remember the last Mirror settings
When Mirror starts successfully, the sidecar SHALL save the complete resolved Mirror settings in SQLite and return them from `GET /mirror/settings` from then on, including after a restart. A stored field whose value is no longer valid SHALL fall back to its default without discarding the other valid stored fields. A failed launch SHALL NOT change saved settings. If saving fails after launch succeeds, the API SHALL still respond `202` and log the error.

#### Scenario: Saved across restarts
- **GIVEN** Mirror was run with `quality: "low"` and `audio: false`
- **WHEN** the sidecar restarts and a client calls `GET /mirror/settings`
- **THEN** the response has `quality: "low"`, `audio: false`, and defaults for the remaining fields

#### Scenario: Outdated stored value
- **GIVEN** the stored `quality` column holds a value that Mirror no longer offers, while `audio` is `false`
- **WHEN** a client calls `GET /mirror/settings`
- **THEN** `quality` falls back to `"balanced"` and `audio` remains `false`

#### Scenario: Launch failed
- **WHEN** `POST /mirror/run` fails because scrcpy cannot be started
- **THEN** the saved Mirror settings do not change

#### Scenario: Saving failed
- **WHEN** scrcpy starts successfully but SQLite cannot be written
- **THEN** `POST /mirror/run` still responds `202` and the error is logged

### Requirement: Keep Mirror endpoints from web pages
Every endpoint under `/mirror` SHALL respond `403` to a request that comes from a web page of another origin or that uses a host name other than `127.0.0.1` or `localhost`.

#### Scenario: Web page runs Mirror
- **WHEN** a web page posts to `/mirror/run`
- **THEN** the API responds `403` and nothing is started

### Requirement: Show dedicated Mirror controls in the app
The app SHALL present Mirror and Dex as built-in modes selectable by pointer or keyboard, with Mirror selected at first. When Mirror is selected and descpy is ready, the app SHALL load Mirror's saved settings from `GET /mirror/settings` and render dedicated controls for Screen, Quality, Audio, Phone screen, and Window. Unsaved edits SHALL be preserved while the app runs, including after switching to Dex and back.

#### Scenario: Mirror selected at startup
- **GIVEN** descpy is ready
- **WHEN** the app opens
- **THEN** Mirror is selected and shows Screen, Quality, Audio, Phone screen, and Window pre-filled with the saved settings

#### Scenario: Mirror settings fail to load
- **WHEN** descpy is ready and `GET /mirror/settings` fails
- **THEN** the app shows a general error message with a Retry action and checks health again

#### Scenario: Narrow window with large text
- **WHEN** the Mirror controls and Run action are shown in a narrow window with text at twice the normal size
- **THEN** nothing overflows, and every option and Run can be activated

### Requirement: Pick a screen of the target device in Mirror
When Mirror is selected for a target device, the app SHALL load displays from `GET /devices/{serial}/displays` with a Refresh action, labeling `0` as "Main screen" and others as "Screen N" (with size when known). Until loaded or on error, Mirror SHALL offer "Main screen" and keep Run available; an unavailable `display_id` SHALL fall back to `0`.

#### Scenario: Second display
- **GIVEN** the target device reports display `0` (`1080x2400`) and display `2` (`1280x720`)
- **WHEN** Mirror is shown
- **THEN** the Screen control offers "Main screen (1080x2400)" and "Screen 2 (1280x720)", and Run sends the chosen `display_id`

#### Scenario: Target device changes to one without the picked display
- **GIVEN** the user picked display `2` on one device
- **WHEN** the user selects another device that only has display `0`
- **THEN** "Main screen" (`0`) is selected

#### Scenario: Displays fail to load
- **WHEN** `GET /devices/{serial}/displays` fails
- **THEN** the app shows an error message and Refresh action next to Screen, offers "Main screen", and keeps Run enabled

### Requirement: Run Mirror from the app
When Mirror is selected, the app SHALL show a Run button that posts the shown settings to `POST /mirror/run` for the target device (selected ready device, or only ready device) and names that device beside it. Run SHALL be disabled with a reason when unhealthy, when no device is ready, when several are ready with none selected, or while launching. The launch result SHALL clear when mode, device, or readiness changes.

#### Scenario: Launch Mirror succeeds
- **GIVEN** one ready device is attached and Mirror is selected
- **WHEN** the user activates Run
- **THEN** `POST /mirror/run` is called for that device with the shown settings, and the app confirms Mirror was launched

#### Scenario: Launch Mirror fails while healthy
- **WHEN** `POST /mirror/run` fails and the follow-up health check still reports healthy
- **THEN** the error is shown next to Run, and Run can be activated again

#### Scenario: Several ready devices with none selected
- **GIVEN** two ready devices are attached and none is selected
- **WHEN** Mirror is shown
- **THEN** Run is disabled and asks the user to select a device
