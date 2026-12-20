## ADDED Requirements

### Requirement: List the built-in features
The API SHALL expose `GET /features`. On success it SHALL respond `200` with a `features` array that has Mirror and then Dex. Each feature SHALL have an `id`, a `name`, a `description` and its `options` in display order. Each option SHALL have an `id`, a `name`, its `choices` (each with a `value` and a `name`), its `default`, its pre-filled `value`, and `depends_on_device`. The request SHALL NOT contact a device.

#### Scenario: First use
- **GIVEN** no feature was run before
- **WHEN** a client calls `GET /features`
- **THEN** the API responds `200` with `mirror` and `dex`, and the `value` of every option is its `default`

#### Scenario: No device attached
- **GIVEN** no device is attached
- **WHEN** a client calls `GET /features`
- **THEN** the API responds `200` with the same features

### Requirement: Offer the Mirror options
Mirror SHALL show a display of the device in a window, and SHALL offer the options Screen, Quality, Audio, Phone screen and Window. Their defaults SHALL be the main screen, Balanced, On, Keep on and Normal. Each choice SHALL only set the scrcpy flags given for it below.

#### Scenario: Screen
- **WHEN** Mirror runs with the display 2 as its screen
- **THEN** scrcpy starts with `--display-id=2`

#### Scenario: Quality
- **WHEN** Mirror runs with the quality Best, Balanced or Low bandwidth
- **THEN** scrcpy starts with `--video-bit-rate=16M`, with `--max-fps=60.0 --max-size=1600 --video-bit-rate=8M`, or with `--max-fps=30.0 --max-size=1024 --video-bit-rate=2M`

#### Scenario: Audio
- **WHEN** Mirror runs with audio on or off
- **THEN** scrcpy starts without an audio flag, or with `--no-audio`

#### Scenario: Phone screen
- **WHEN** Mirror runs with the phone screen kept on or turned off
- **THEN** scrcpy starts with `--stay-awake`, or with `--stay-awake --turn-screen-off`

#### Scenario: Window
- **WHEN** Mirror runs with a normal window, always on top or fullscreen
- **THEN** scrcpy starts without a window flag, with `--always-on-top`, or with `--fullscreen`

### Requirement: Offer the Dex options
Dex SHALL open a new display on the device in a window, with the device's home screen on it, and SHALL offer the options Resolution, When the window closes, Audio and Window. Their defaults SHALL be 1920x1080, Move apps to the phone, On and Normal. Audio and Window SHALL work as they do for Mirror.

#### Scenario: Resolution
- **WHEN** Dex runs with the resolution 1280x720, 1920x1080 or 2560x1440
- **THEN** scrcpy starts with `--new-display=1280x720/160`, `--new-display=1920x1080/160` or `--new-display=2560x1440/213`

#### Scenario: When the window closes
- **WHEN** Dex runs with apps moved to the phone or closed at the end
- **THEN** scrcpy starts with `--no-vd-destroy-content`, or without that flag

### Requirement: Keep some behavior fixed
Mirror and Dex SHALL always let the user control the device. Dex SHALL always show the keyboard on the phone, open the home screen and have desktop decorations. A client SHALL NOT be able to change this.

#### Scenario: Any combination
- **WHEN** Mirror or Dex runs with any combination of options
- **THEN** scrcpy starts without `--no-control`, `--start-app` and `--no-vd-system-decorations`

#### Scenario: Keyboard in Dex
- **WHEN** Dex runs with any combination of options
- **THEN** scrcpy starts with `--display-ime-policy=fallback`

### Requirement: List the choices for a device
The API SHALL expose `GET /features/{feature_id}/options/{option_id}/choices` with a required `serial`. On success it SHALL respond `200` with the `choices` that the option has on that device, and the pre-filled `value`. For the screen option of Mirror, the choices SHALL be the device's active displays, with the main screen first, named with their size when it is known. The request SHALL NOT open a window.

#### Scenario: Two displays
- **GIVEN** a device has its main screen of 1080x2400 and a second display with id 2 of 1280x720
- **WHEN** a client asks for the choices of Mirror's screen option for that device
- **THEN** the API responds `200` with the values `0`, named "Main screen (1080x2400)", and `2`, named "Screen 2 (1280x720)"

#### Scenario: Device not attached
- **WHEN** a client asks for the screens of a serial that isn't attached
- **THEN** the API responds `502` with a `detail` message that contains no tool output

#### Scenario: Tool missing
- **WHEN** a client asks for the screens of a device and the mirroring tool can't be found
- **THEN** the API responds `503` with a `detail` message that says so

#### Scenario: Unknown option
- **WHEN** a client asks for the choices of a feature or option that doesn't exist
- **THEN** the API responds `404`

### Requirement: Run a feature on a device
The API SHALL expose `POST /features/{feature_id}/run`, which takes a JSON body with the device `serial` and optional `options`, a map from option id to value. It SHALL start scrcpy for that device only and respond `202` without waiting; `202` means started, not mirrored. An option that is left out SHALL use its default. A body SHALL NOT be able to carry scrcpy flags. If scrcpy or adb can't be found or started, the API SHALL respond `503`.

#### Scenario: Run Dex
- **WHEN** a client posts `{"serial": "1A2B3C4D", "options": {"resolution": "1280x720"}}` to `/features/dex/run`
- **THEN** the API responds `202`, and scrcpy starts for that serial with a new display of 1280x720

#### Scenario: Value that isn't allowed
- **WHEN** a client posts an option that the feature doesn't have, or a value that the option doesn't allow
- **THEN** the API responds `422` with a `detail` message, and nothing is started or saved

#### Scenario: Invalid body
- **WHEN** a client posts an empty serial, a serial with a NUL character, no serial or an unknown field
- **THEN** the API responds `422`, and nothing is started

#### Scenario: Serial that looks like an option
- **WHEN** a client posts the serial `--record=x.mp4`
- **THEN** it is treated as a serial only, and nothing is recorded

#### Scenario: Unknown feature
- **WHEN** a client posts to `/features/unknown/run`
- **THEN** the API responds `404`, and nothing is started

### Requirement: Remember the last options of each feature
When a feature was started, the sidecar SHALL save the values it ran with, for that feature only, and return them as the pre-filled values from then on, also after a restart. A saved option or value that the feature no longer has SHALL be ignored, and the default used. A saved value that depends on the device SHALL only be pre-filled by the choices endpoint, and only when that device still has it. The features themselves SHALL NOT be stored.

#### Scenario: Next time
- **GIVEN** Mirror was run with Low bandwidth and audio off
- **WHEN** the sidecar restarts and a client calls `GET /features`
- **THEN** Mirror's `value` for quality is Low bandwidth and for audio is off, and Dex has its defaults

#### Scenario: Value no longer offered
- **GIVEN** the saved quality isn't a choice anymore
- **WHEN** a client calls `GET /features`
- **THEN** the `value` for quality is its default, and the other saved values are kept

#### Scenario: Display gone
- **GIVEN** Mirror was last run with display 2, and the device now has only its main screen
- **WHEN** a client asks for the choices of the screen option for that device
- **THEN** the `value` is `0`

#### Scenario: Launch failed
- **WHEN** a run fails because scrcpy can't be started
- **THEN** the saved values don't change

#### Scenario: Saving failed
- **WHEN** scrcpy was started but the values can't be saved
- **THEN** the API still responds `202`, and the cause is logged

### Requirement: Keep features from web pages
Every endpoint under `/features` SHALL respond `403` to a request that comes from a web page of another origin or that uses a host name other than `127.0.0.1` or `localhost`.

#### Scenario: Web page runs a feature
- **WHEN** a web page posts to `/features/mirror/run`
- **THEN** the API responds `403`, and nothing is started

### Requirement: Show the features in the app
The app SHALL show the features by name and description, and let the user choose one at a time, by pointer or keyboard. Mirror SHALL be chosen at first. Below them it SHALL show the options of the chosen feature, each with its name, its choices and the pre-filled choice selected. Choices the user changed SHALL be kept while the app runs, also after choosing the other feature and coming back. The app SHALL build this from the API's answer, so that a new feature or option needs no app change.

#### Scenario: Choose Dex
- **WHEN** the user chooses Dex
- **THEN** the app shows Resolution, When the window closes, Audio and Window, with the values last used

#### Scenario: Features can't be loaded
- **WHEN** descpy is ready but the features can't be loaded
- **THEN** the app shows a general message with a way to try again, and checks health again

#### Scenario: Narrow window with large text
- **WHEN** the options are shown in a narrow window with text at twice the normal size
- **THEN** nothing overflows, and every choice and Run can be activated

### Requirement: Pick a screen of the chosen device
When an option depends on the device, the app SHALL load its choices for the device that the feature will run on, and SHALL offer to load them again. Until they have loaded, and when loading fails, it SHALL offer the default, and Run SHALL stay available.

#### Scenario: Second display
- **GIVEN** the chosen device has two displays
- **WHEN** Mirror is chosen
- **THEN** the app offers both, and Run uses the chosen one

#### Scenario: Other device chosen
- **GIVEN** the user picked the second display of one device
- **WHEN** the user selects a device that doesn't have that display
- **THEN** the main screen is selected

#### Scenario: Screens can't be loaded
- **WHEN** the screens can't be loaded
- **THEN** the app says so next to the option, offers the main screen and a way to try again

### Requirement: Run the chosen feature in the app
The app SHALL have one Run button, which runs the chosen feature with the shown options. It SHALL run on the selected device or, when none is selected, on the only ready device, and SHALL name that device next to the button. The button SHALL be disabled while a launch is in progress.

#### Scenario: One ready device
- **WHEN** one ready device is attached and the user activates Run
- **THEN** the chosen feature starts on that device with the shown options

#### Scenario: Selected device
- **GIVEN** two ready devices are attached
- **WHEN** the user selects the second one and activates Run
- **THEN** the chosen feature starts on the second device

### Requirement: Explain why nothing can run
Run SHALL be disabled, with the reason shown next to it, when the app can't mirror, when no device is ready, and when several are ready and none is selected.

#### Scenario: No ready device
- **WHEN** no ready device is attached
- **THEN** Run is disabled, and the app says that a ready device is needed

#### Scenario: Several ready devices
- **WHEN** two ready devices are attached and none is selected
- **THEN** Run is disabled, and the app asks the user to select one

#### Scenario: Can't mirror
- **WHEN** descpy is unhealthy
- **THEN** Run is disabled, and no feature can be started with the keyboard either

### Requirement: Show how the launch went
The app SHALL show the result of a launch next to the Run button. The result SHALL disappear when the feature, the device or readiness changes.

#### Scenario: Started
- **WHEN** a launch succeeds
- **THEN** the app says that the feature was launched

#### Scenario: Launch fails while healthy
- **WHEN** a launch fails and the new health check still reports healthy
- **THEN** the error is shown next to the button, and Run can be activated again
