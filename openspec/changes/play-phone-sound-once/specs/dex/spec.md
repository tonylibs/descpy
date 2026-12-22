## MODIFIED Requirements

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
- **THEN** the window starts with `--no-audio` in both cases, and only `audio: true` makes the sidecar play the sound of the phone as `phone-sound` specifies

#### Scenario: Window mode
- **WHEN** Dex runs with `window_mode` set to `"normal"`, `"always_on_top"`, or `"fullscreen"`
- **THEN** scrcpy starts without a window flag, with `--always-on-top`, or with `--fullscreen`
