## ADDED Requirements

### Requirement: Read the last-used Camera settings
The API SHALL expose `GET /camera/settings`, responding `200` with `facing` (`"back"`, `"front"`), `quality` (`"720p"`, `"1080p"`, `"1440p"`), `rotation` (`0`, `90`, `180`, `270`) and `microphone` (boolean). On first use it SHALL return defaults (`back`, `1080p`, `0`, `false`). It SHALL NOT contact a device, and SHALL respond `503` with a fixed `detail` if storage cannot be read.

#### Scenario: First use
- **GIVEN** Camera has never been opened before
- **WHEN** a client calls `GET /camera/settings`
- **THEN** the API responds `200` with `{"facing": "back", "quality": "1080p", "rotation": 0, "microphone": false}`

#### Scenario: No device attached
- **GIVEN** no device is attached
- **WHEN** a client calls `GET /camera/settings`
- **THEN** the API responds `200` with the saved or default Camera settings

#### Scenario: Storage unavailable
- **GIVEN** the SQLite database cannot be opened or read
- **WHEN** a client calls `GET /camera/settings`
- **THEN** the API responds `503` with `{"detail": "storage unavailable"}`

### Requirement: Open the camera of a device
The API SHALL expose `POST /camera/run`, taking a JSON body with a required device `serial` and optional typed Camera settings, which default when omitted. Unknown fields and raw scrcpy flags SHALL be rejected with `422`. It SHALL start scrcpy for that device only, and respond `202` once scrcpy has kept running for 10 seconds or has ended normally. `202` means that no failure was seen, not that the picture is visible.

#### Scenario: Open with defaults
- **WHEN** a client posts `{"serial": "1A2B3C4D"}` to `/camera/run` for a device with Android 12 or later, and scrcpy keeps running
- **THEN** scrcpy starts for `1A2B3C4D` with exactly `--camera-ar=16:9`, `--camera-facing=back`, `--max-size=1920`, `--no-audio`, `--orientation=0` and `--video-source=camera`, and the API responds `202` after 10 seconds while scrcpy keeps running

#### Scenario: Window closed right away
- **WHEN** scrcpy ends with exit code `0` two seconds after it was started
- **THEN** the API responds `202` at once

#### Scenario: Invalid setting or unknown field
- **WHEN** a client posts an invalid facing, quality or rotation, an unknown field, an empty serial, a serial containing a NUL character, or no serial to `/camera/run`
- **THEN** the API responds `422`, nothing is started, and saved Camera settings do not change

#### Scenario: Tool missing
- **WHEN** a client posts to `/camera/run` and scrcpy or adb cannot be found
- **THEN** the API responds `503` with a `detail` message that contains no tool output

### Requirement: Map Camera settings to scrcpy flags
Camera SHALL always set `--video-source=camera` and `--camera-ar=16:9`, so that each quality is a widescreen picture. It SHALL only set the other flags defined for each setting. It SHALL never set `--no-control`, because the zoom and flashlight shortcuts of the window need it and scrcpy blocks phone input in camera mode by itself. It SHALL never set `--camera-id`, `--camera-size`, `--camera-fps` or `--camera-high-speed`.

#### Scenario: Camera
- **WHEN** Camera is opened with `facing` set to `"back"` or `"front"`
- **THEN** scrcpy starts with `--camera-facing=back` or `--camera-facing=front`

#### Scenario: Quality
- **WHEN** Camera is opened with `quality` set to `"720p"`, `"1080p"` or `"1440p"`
- **THEN** scrcpy starts with `--max-size=1280`, `--max-size=1920` or `--max-size=2560`, and with `--camera-ar=16:9` each time

#### Scenario: Rotation
- **WHEN** Camera is opened with `rotation` set to `0`, `90`, `180` or `270`
- **THEN** scrcpy starts with `--orientation=0`, `--orientation=90`, `--orientation=180` or `--orientation=270`

#### Scenario: Phone microphone
- **WHEN** Camera is opened with `microphone: true` or `microphone: false`
- **THEN** scrcpy starts without an audio flag, so that it uses the phone's microphone, or with `--no-audio`

### Requirement: Require Android 12 for Camera
Before it starts scrcpy, `POST /camera/run` SHALL read the Android version from the device. It SHALL respond `409` when the API level is below 31, with a `detail` message that names the needed and the present Android version. When the version can't be read within two seconds, it SHALL respond `502` with a `detail` message that the phone didn't answer. In both cases it SHALL start nothing and keep the saved settings.

#### Scenario: Android 11
- **WHEN** a client posts to `/camera/run` for a device with Android 11 (API level 30)
- **THEN** the API responds `409` with `{"detail": "Camera needs Android 12 or later. This phone has Android 11."}`, and scrcpy is not started

#### Scenario: Oldest supported version
- **WHEN** a client posts to `/camera/run` for a device with Android 12 (API level 31)
- **THEN** scrcpy is started

#### Scenario: Device not attached
- **WHEN** a client posts to `/camera/run` with the serial of a device that isn't attached
- **THEN** the API responds `502` with `{"detail": "The phone didn't answer. Check that it is connected, then try again."}`, and scrcpy is not started

### Requirement: Report a camera that can't be opened
If scrcpy ends with an exit code other than `0` within 10 seconds of being started, `POST /camera/run` SHALL respond `502` as soon as it ends, with a plain-language `detail` that tells the user what to try. The message SHALL be the same for every cause and SHALL NOT contain scrcpy output or an exit code. The exit code SHALL be logged. A failure after that time is not reported.

#### Scenario: Camera busy or quality refused
- **WHEN** scrcpy prints `private output` and ends with exit code `1` or `2` three seconds after it was started
- **THEN** the API responds `502` with `{"detail": "The camera couldn't be opened. Close other apps that use the camera or choose a lower quality, then try again."}`

### Requirement: Remember the last Camera settings
Before it responds `202`, `POST /camera/run` SHALL save the complete resolved Camera settings in SQLite. `GET /camera/settings` SHALL return them from then on, including after a restart. Saved Mirror and Dex settings SHALL NOT change. A stored field whose value is no longer valid SHALL fall back to its default without discarding the other fields. A refused or failed request SHALL NOT change saved settings.

#### Scenario: Saved across restarts
- **GIVEN** Camera was opened with `facing: "front"`, `quality: "720p"`, `rotation: 90` and `microphone: true`
- **WHEN** the sidecar restarts and a client calls `GET /camera/settings`
- **THEN** the response has these four values, and Mirror and Dex keep their own settings

#### Scenario: Outdated stored value
- **GIVEN** the stored `rotation` is `45`, while `facing` is `"front"`
- **WHEN** a client calls `GET /camera/settings`
- **THEN** `rotation` falls back to `0` and `facing` remains `"front"`

#### Scenario: Camera not opened
- **WHEN** `POST /camera/run` responds `409`, `502` or `503`
- **THEN** the saved Camera settings do not change

#### Scenario: Saving failed
- **WHEN** the camera is opened but SQLite cannot be written
- **THEN** `POST /camera/run` still responds `202` and the error is logged

### Requirement: Keep Camera endpoints from web pages
Every endpoint under `/camera` SHALL respond `403` to a request that comes from a web page of another origin or that uses a host name other than `127.0.0.1` or `localhost`.

#### Scenario: Web page opens the camera
- **WHEN** a web page posts to `/camera/run`
- **THEN** the API responds `403` and nothing is started

### Requirement: Show dedicated Camera controls in the app
When the user selects Camera and descpy is ready, the app SHALL load Camera's saved settings from `GET /camera/settings` and render dedicated controls for Camera, Quality, Rotation and Phone microphone. Unsaved edits SHALL be preserved while the app runs, including after switching to another mode and back.

#### Scenario: Choose Camera
- **WHEN** the user chooses Camera
- **THEN** the app shows Camera, Quality, Rotation and Phone microphone pre-filled with the last-used settings

#### Scenario: Switch modes and back
- **WHEN** the user changes Quality, switches to Mirror and returns to Camera
- **THEN** the changed quality is still selected

#### Scenario: Camera settings fail to load
- **WHEN** descpy is ready and `GET /camera/settings` fails
- **THEN** the app shows a general error message with a Retry action and checks health again

#### Scenario: Narrow window with large text
- **WHEN** the mode cards, the Camera controls, the hints and the Open camera action are shown in a narrow window with text at twice the normal size
- **THEN** nothing overflows, and every option and action can be activated

### Requirement: Explain the camera window
While Camera is selected and descpy is ready, the app SHALL show the shortcuts that work in the camera window, with the actual key instead of scrcpy's name for it: left Alt with the up and down arrow keys for zoom, left Alt+T to turn the flashlight on, and left Alt+Shift+T to turn it off. It SHALL also say that Windows doesn't list the phone as a webcam, and that for video calls the user captures the window in OBS and starts OBS's virtual camera.

#### Scenario: Read the hints
- **WHEN** the user chooses Camera
- **THEN** the zoom and flashlight shortcuts and the note about video calls are visible, and screen readers can read them

### Requirement: Show Camera as unavailable on old devices
When the target device (the selected ready device, or the only ready device) has an API level below 31, the app SHALL show Camera as unavailable with the reason, and SHALL NOT let the user select it. If Camera is already selected, it SHALL stay selected with Open camera disabled and the reason next to it. A device whose version is unknown SHALL NOT make Camera unavailable.

#### Scenario: Android 11 phone
- **GIVEN** the only ready device has Android 11
- **WHEN** the user looks at the modes
- **THEN** Camera says "Needs Android 12 or later. This phone has Android 11." and can't be selected with the pointer or the keyboard

#### Scenario: Switch to an older phone
- **GIVEN** Camera is selected for a phone with Android 14
- **WHEN** the user selects a phone with Android 11
- **THEN** Camera stays selected, and Open camera is disabled with the reason

#### Scenario: Unknown version
- **WHEN** the target device is ready but its Android version is unknown
- **THEN** Camera can be selected and opened

### Requirement: Open the camera from the app
When Camera is selected, the app SHALL show an **Open camera** button that posts the shown settings to `POST /camera/run` for the target device and names that device beside it. It SHALL be disabled with a reason when descpy is unhealthy, when no device is ready, when several are ready with none selected, or when the device is too old, and disabled while the camera is being opened. The result SHALL clear when mode, device or readiness changes.

#### Scenario: Camera opens
- **GIVEN** one ready device with Android 14 is attached and Camera is selected
- **WHEN** the user activates Open camera
- **THEN** the app shows "Opening camera…", and "Camera was opened." once the API responds `202`

#### Scenario: Slow answer
- **WHEN** `POST /camera/run` takes 12 seconds to respond
- **THEN** the app still waits for the answer and doesn't report the service as unreachable

#### Scenario: Camera doesn't open
- **WHEN** `POST /camera/run` responds `502` and the follow-up health check still reports healthy
- **THEN** the message of the response is shown with a Retry button, which tries again with the settings that are shown at that time

#### Scenario: Several ready devices with none selected
- **GIVEN** two ready devices are attached and none is selected
- **WHEN** Camera is selected
- **THEN** Open camera is disabled and the app asks the user to select a device

#### Scenario: Can't mirror
- **WHEN** descpy is unhealthy
- **THEN** Open camera is disabled, and the camera can't be opened with the keyboard either
