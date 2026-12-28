## ADDED Requirements

### Requirement: Turn the sound of a phone on
`POST /audio/start` SHALL accept a JSON body with only `serial`, turn Audio on for that device and answer `202` without waiting for the sound. If Audio is already on for the device, it SHALL change nothing and answer `202`. The sidecar SHALL refuse a device older than Android 11 (API level 30). No window SHALL open.

#### Scenario: Turn on
- **WHEN** a client sends `{"serial": "1A2B3C4D"}` for a phone with Android 14
- **THEN** the API responds `202`, the state of Audio is `connecting`, and one scrcpy without a window starts for the phone

#### Scenario: Turn on twice
- **GIVEN** Audio is on for a phone
- **WHEN** a client turns it on again
- **THEN** the API responds `202`, and no other scrcpy starts

#### Scenario: Phone is too old
- **WHEN** a client turns Audio on for a phone with Android 10
- **THEN** the API responds `409` with a `detail` that names Android 11 as the minimum and Android 10 as the version of the phone, and nothing starts

#### Scenario: Phone doesn't answer
- **WHEN** a client turns Audio on for a phone that isn't attached
- **THEN** the API responds `502` with a `detail` that tells the user to check the connection, and nothing starts

#### Scenario: Tool is missing
- **WHEN** scrcpy or adb can't be found
- **THEN** the API responds `503`, and the state stays as it was

#### Scenario: Two phones
- **WHEN** Audio is turned on for two phones
- **THEN** both play at the same time, and turning one off doesn't affect the other

### Requirement: Turn the sound of a phone off
`POST /audio/stop` SHALL accept a JSON body with only `serial`, turn Audio off for that device at once, and answer `204`, also while it is connecting or already off.

#### Scenario: Turn off
- **GIVEN** Audio is on and no window with sound is open
- **WHEN** a client turns it off
- **THEN** the API responds `204`, the state is `off`, and the scrcpy for sound ends

#### Scenario: Turn off while connecting
- **WHEN** a client turns Audio off before the sound plays
- **THEN** the state is `off` at once, and no scrcpy for sound is left

#### Scenario: Turn off and on again while connecting
- **WHEN** Audio is turned off and on again before its first start is over
- **THEN** the sound plays, with exactly one scrcpy

#### Scenario: Window with sound is open
- **GIVEN** Audio is on and a window with sound is open
- **WHEN** a client turns Audio off
- **THEN** the state is `off` with `window_plays: true`, and the sound goes on

### Requirement: Report the state of Audio
`GET /devices/{serial}/audio/events` SHALL send server-sent events. The first SHALL hold the state at that moment, and one SHALL follow each change. Each event SHALL hold `state` (`off`, `connecting`, `playing` or `ended`), `reason`, `window_plays` and `now_playing`. The sidecar SHALL keep the state while no client follows it.

#### Scenario: Successful start
- **WHEN** Audio is turned on while a client follows the phone
- **THEN** the client receives `connecting` and then `playing`

#### Scenario: Client connects later
- **GIVEN** the sound ended while no client followed the phone
- **WHEN** a client starts following it
- **THEN** its first event is `ended` with the reason

#### Scenario: Sidecar stops
- **WHEN** the sidecar stops while a client follows a phone
- **THEN** the stream ends, and the sound ends

### Requirement: Report `playing` only when the sound plays
The state SHALL become `playing` only after the phone shows that its sound is being captured. If the phone doesn't show it, the state SHALL become `playing` once the scrcpy for sound has run for 10 seconds, because it ends earlier if the phone refuses.

#### Scenario: Phone shows the capture
- **WHEN** the phone reports that scrcpy is recording its output
- **THEN** the state becomes `playing`

#### Scenario: Phone doesn't show it
- **WHEN** the phone's report can't be read, and the scrcpy for sound still runs after 10 seconds
- **THEN** the state becomes `playing`

### Requirement: Say why the sound ended
`reason` SHALL be `null` unless the state is `ended`. Then it SHALL be `could_not_start` if the sound never played, `unlock_phone` if it never played on a phone with Android 11, which has to be unlocked for it, `disconnected` if the connection to the phone was lost, and `stopped` in every other case. The sound SHALL NOT start again by itself.

#### Scenario: Sound can't start
- **WHEN** the scrcpy for sound ends before the sound plays
- **THEN** the client receives `ended` with `could_not_start`, never `playing`, and Audio can be turned on again

#### Scenario: Sound can't start on Android 11
- **WHEN** the same happens on a phone with Android 11
- **THEN** the reason is `unlock_phone`

#### Scenario: Phone is disconnected
- **GIVEN** the state is `playing`
- **WHEN** the phone is unplugged
- **THEN** the client receives `ended` with `disconnected`, and the sound doesn't start again when the phone is back

### Requirement: Press a media button
`POST /audio/button` SHALL accept a JSON body with only `serial` and `button`, one of `previous`, `play_pause` and `next`. It SHALL send that button once to the phone, as a headset would, and answer `204`. The sidecar SHALL NOT repeat a press that may have arrived. A press SHALL NOT change the state of Audio.

#### Scenario: Press Next
- **GIVEN** the state is `playing`
- **WHEN** a client sends `{"serial": "1A2B3C4D", "button": "next"}`
- **THEN** the API responds `204`, and the phone gets one press of Next

#### Scenario: Pause
- **WHEN** a client presses `play_pause` while music plays
- **THEN** the music pauses, and the state stays `playing`

#### Scenario: Press can't be sent
- **WHEN** the phone doesn't answer
- **THEN** the API responds `502` with a `detail` for the user, the press isn't sent again, and the state stays as it was

#### Scenario: Sound isn't on
- **WHEN** a client presses a button while the state isn't `playing`
- **THEN** the API responds `409`, and nothing is sent to the phone

#### Scenario: Unknown button
- **WHEN** a client sends another button, a key code or another field
- **THEN** the API responds `422`, and nothing is sent to the phone

### Requirement: Report what plays
While the state is `playing`, `now_playing` SHALL describe the app that gets the button presses, and be at most about 2 seconds old. It SHALL hold `track` (usually title, artist and album), `app` (its name), `is_playing` and `buttons`. The first three SHALL be `null` while they aren't known. If there is no such app, or the answer of the phone can't be read, `now_playing` SHALL be `null`.

#### Scenario: Music plays
- **GIVEN** the state is `playing`
- **WHEN** a music app plays "Tone One" by "The Sines" from "Basic"
- **THEN** `now_playing` holds `"track": "Tone One, The Sines, Basic"`, the name of the app and `"is_playing": true`

#### Scenario: Next track
- **WHEN** the app goes to the next track
- **THEN** the client receives the new track within about 2 seconds

#### Scenario: Nothing to show
- **WHEN** no app offers media controls, or a phone call gets the button presses
- **THEN** `now_playing` is `null`

#### Scenario: Answer can't be read
- **WHEN** the phone answers in a format that the sidecar doesn't know, or doesn't answer
- **THEN** `now_playing` is `null`, and the state stays `playing`

### Requirement: Report the buttons that the app supports
`buttons` SHALL hold those of `previous`, `play_pause` and `next` that the app says it supports, and all three if it doesn't say so.

#### Scenario: App without Next
- **WHEN** a video app says that it supports only playing and pausing
- **THEN** `buttons` is `["play_pause"]`

#### Scenario: App says nothing
- **WHEN** an app offers media controls without saying which buttons it supports
- **THEN** `buttons` holds all three

### Requirement: Keep what plays private
The sidecar SHALL ask the phone what plays only while the state is `playing` and a client follows the phone. Track texts SHALL NOT be logged or saved by the sidecar or the app.

#### Scenario: Answer in the log
- **WHEN** the sidecar can't read the answer of the phone
- **THEN** the log says so without the text of a track

#### Scenario: Nobody watches
- **WHEN** the last client stops following the phone
- **THEN** the sidecar stops asking the phone what plays, and the sound goes on

### Requirement: Protect Audio from web pages and raw commands
Every endpoint of Audio SHALL reject requests from web pages. A client SHALL NOT be able to pass scrcpy options, key codes or shell commands.

#### Scenario: Web page
- **WHEN** a web page calls an endpoint of Audio
- **THEN** the API responds `403`, and nothing changes

#### Scenario: Unknown field
- **WHEN** a client sends a field that isn't defined
- **THEN** the API responds `422`

### Requirement: Offer Audio in the app
The app SHALL offer the mode Audio, with the description "Play your phone's sound on this PC.", next to its other modes. It SHALL say "The phone itself is silent while this plays."

#### Scenario: Phone is too old
- **WHEN** the chosen phone has Android 10
- **THEN** Audio is disabled, and the reason names Android 11 as the minimum

#### Scenario: Narrow window
- **WHEN** the window is narrow and the text is twice its normal size
- **THEN** everything on the screen can be read and used

### Requirement: Show the state of Audio in the app
For the chosen device, the app SHALL show what the sidecar reports, also after the user switched the mode or the device:

- `off`: Start
- `connecting`: "Connecting…" and Stop
- `playing`: "Sound is on", Stop, and the media buttons
- `ended`: the reason in plain words, and Start

#### Scenario: Start and stop
- **WHEN** the user presses Start
- **THEN** the screen shows "Connecting…" with Stop, and "Sound is on" once the sound plays

#### Scenario: Return to a phone
- **GIVEN** the sound of a phone is on
- **WHEN** the user opens another mode or chooses another device, and then returns
- **THEN** the screen shows that the sound is on

#### Scenario: Window keeps the sound
- **WHEN** the user presses Stop while a window with sound is open
- **THEN** the screen says that the sound goes on for the open window, and offers Start

#### Scenario: Phone is disconnected
- **WHEN** the phone is unplugged while its sound is on
- **THEN** the screen says that the phone was disconnected, and the sound doesn't start again by itself

### Requirement: Offer media buttons in the app
While the sound is on, the app SHALL show Previous, Play/Pause and Next, and above them the track, the app and "Playing" or "Paused". Each click SHALL be sent exactly once. A button that the app on the phone doesn't support SHALL be disabled. If nothing is known about what plays, the app SHALL show no information, and all three buttons SHALL be enabled.

#### Scenario: Buttons only while the sound is on
- **WHEN** the state isn't `playing`
- **THEN** no media button is shown

#### Scenario: Press fails
- **WHEN** a press can't be sent
- **THEN** the screen shows a plain message, the sound stays on, and the app doesn't send the press again

#### Scenario: Nothing known
- **WHEN** `now_playing` is `null`
- **THEN** no track, app or status is shown, and all three buttons are enabled

### Requirement: End the sound with descpy
Audio SHALL end when descpy is closed. On Windows, no process for sound SHALL be left after the app or its sidecar crashed.

#### Scenario: Close descpy
- **WHEN** the user closes descpy while the sound is on
- **THEN** the sound ends, and the phone plays its own sound again
