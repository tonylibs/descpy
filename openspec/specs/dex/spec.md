# dex Specification

## Purpose

Lets users and API clients open a desktop on a new virtual display of a device with typed settings, which are remembered separately from those of Mirror.

## Requirements

### Requirement: Read the last-used Dex settings
The API SHALL expose `GET /dex/settings`, responding `200` with `resolution` (`"1280x720"`, `"1920x1080"`, `"2560x1440"`), `on_close` (`"move"`, `"close"`), `audio` (boolean), and `window_mode` (`"normal"`, `"always_on_top"`, `"fullscreen"`). On first use it SHALL return defaults (`1920x1080`, `move`, `true`, `normal`). It SHALL NOT contact a device, and SHALL respond `503` with a fixed `detail` if storage cannot be read.

#### Scenario: First use
- **GIVEN** Dex has never been run before
- **WHEN** a client calls `GET /dex/settings`
- **THEN** the API responds `200` with `{"resolution": "1920x1080", "on_close": "move", "audio": true, "window_mode": "normal"}`

#### Scenario: No device attached
- **GIVEN** no device is attached
- **WHEN** a client calls `GET /dex/settings`
- **THEN** the API responds `200` with the saved or default Dex settings

#### Scenario: Storage unavailable
- **GIVEN** the SQLite database cannot be opened or read
- **WHEN** a client calls `GET /dex/settings`
- **THEN** the API responds `503` with `{"detail": "storage unavailable"}`

### Requirement: Run Dex on a device
The API SHALL expose `POST /dex/run`, taking a JSON body with a required device `serial` and optional typed Dex settings (`resolution`, `on_close`, `audio`, `window_mode`). Omitted settings SHALL use their defaults. Unknown fields and raw scrcpy flags SHALL be rejected with `422`. It SHALL start scrcpy for that device only and respond `202` without waiting; `202` means started, not running. If scrcpy or adb cannot be found or started, it SHALL respond `503`.

#### Scenario: Run with custom resolution
- **WHEN** a client posts `{"serial": "1A2B3C4D", "resolution": "1280x720"}` to `/dex/run`
- **THEN** the API responds `202`, and scrcpy starts for `1A2B3C4D` with `--new-display=1280x720/160`, `--no-vd-destroy-content`, and `--display-ime-policy=fallback`

#### Scenario: Invalid setting or unknown field
- **WHEN** a client posts an invalid resolution, an unknown field, an empty serial, a serial containing a NUL character, or no serial to `/dex/run`
- **THEN** the API responds `422`, nothing is started, and saved Dex settings do not change

#### Scenario: Tool missing
- **WHEN** a client posts to `/dex/run` and scrcpy or adb cannot be found
- **THEN** the API responds `503` with a `detail` message that contains no tool output

### Requirement: Map Dex settings to scrcpy flags
Dex SHALL open a new virtual display on the device with desktop decorations and the home screen, SHALL always set `--display-ime-policy=fallback`, SHALL always allow device control, and SHALL never set `--no-control`, `--start-app`, or `--no-vd-system-decorations`.

#### Scenario: Resolution
- **WHEN** Dex runs with `resolution` set to `"1280x720"`, `"1920x1080"`, or `"2560x1440"`
- **THEN** scrcpy starts with `--new-display=1280x720/160`, `--new-display=1920x1080/160`, or `--new-display=2560x1440/213`

#### Scenario: When the window closes
- **WHEN** Dex runs with `on_close: "move"` or `on_close: "close"`
- **THEN** scrcpy starts with `--no-vd-destroy-content`, or without that flag

#### Scenario: Audio
- **WHEN** Dex runs with `audio: true` or `audio: false`
- **THEN** scrcpy starts without an audio flag, or with `--no-audio`

#### Scenario: Window mode
- **WHEN** Dex runs with `window_mode` set to `"normal"`, `"always_on_top"`, or `"fullscreen"`
- **THEN** scrcpy starts without a window flag, with `--always-on-top`, or with `--fullscreen`

### Requirement: Remember the last Dex settings
When Dex starts successfully, the sidecar SHALL save the complete resolved Dex settings in SQLite and return them from `GET /dex/settings` from then on, including after a restart, without affecting saved Mirror settings. A stored field whose value is no longer valid SHALL fall back to its default without discarding the other valid stored fields. A failed launch SHALL NOT change saved settings. If saving fails after launch succeeds, the API SHALL still respond `202` and log the error.

#### Scenario: Saved across restarts without affecting Mirror
- **GIVEN** Dex was run with `resolution: "2560x1440"` and `on_close: "close"`
- **WHEN** the sidecar restarts and a client calls `GET /dex/settings` and `GET /mirror/settings`
- **THEN** Dex returns `resolution: "2560x1440"` and `on_close: "close"`, and Mirror keeps its own settings

#### Scenario: Outdated stored value
- **GIVEN** the stored `resolution` column holds a value that Dex no longer offers, while `on_close` is `"close"`
- **WHEN** a client calls `GET /dex/settings`
- **THEN** `resolution` falls back to `"1920x1080"` and `on_close` remains `"close"`

#### Scenario: Launch failed
- **WHEN** `POST /dex/run` fails because scrcpy cannot be started
- **THEN** the saved Dex settings do not change

#### Scenario: Saving failed
- **WHEN** scrcpy starts successfully but SQLite cannot be written
- **THEN** `POST /dex/run` still responds `202` and the error is logged

### Requirement: Keep Dex endpoints from web pages
Every endpoint under `/dex` SHALL respond `403` to a request that comes from a web page of another origin or that uses a host name other than `127.0.0.1` or `localhost`.

#### Scenario: Web page runs Dex
- **WHEN** a web page posts to `/dex/run`
- **THEN** the API responds `403` and nothing is started

### Requirement: Show dedicated Dex controls in the app
When the user selects Dex and descpy is ready, the app SHALL load Dex's saved settings from `GET /dex/settings` and render dedicated controls for Resolution, When the window closes, Audio, and Window. Unsaved edits SHALL be preserved while the app runs, including after switching to Mirror and back.

#### Scenario: Choose Dex
- **WHEN** the user chooses Dex
- **THEN** the app shows Resolution, When the window closes, Audio, and Window pre-filled with Dex's last-used settings

#### Scenario: Dex settings fail to load
- **WHEN** descpy is ready and `GET /dex/settings` fails
- **THEN** the app shows a general error message with a Retry action and checks health again

#### Scenario: Narrow window with large text
- **WHEN** the Dex controls and Run action are shown in a narrow window with text at twice the normal size
- **THEN** nothing overflows, and every option and Run can be activated

### Requirement: Run Dex from the app
When Dex is selected, the app SHALL show a Run button that posts the shown Dex settings to `POST /dex/run` for the target device (the selected ready device, or the only ready device), naming that device next to the button. Run SHALL follow the same disabled states, explanations, and result-clearing rules as Mirror.

#### Scenario: Launch Dex on selected device
- **GIVEN** two ready devices are attached, the second is selected, and Dex is chosen
- **WHEN** the user activates Run
- **THEN** `POST /dex/run` is called for the second device with the shown Dex settings, and the app confirms Dex was launched

#### Scenario: Can't mirror
- **WHEN** descpy is unhealthy
- **THEN** Run is disabled, and Dex cannot be started with the keyboard either
