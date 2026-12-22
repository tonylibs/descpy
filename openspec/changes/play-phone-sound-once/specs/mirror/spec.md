## MODIFIED Requirements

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
- **THEN** the window starts with `--no-audio` in both cases, and only `audio: true` makes the sidecar play the sound of the phone as `phone-sound` specifies

#### Scenario: Phone screen
- **WHEN** Mirror runs with `phone_screen: "on"` or `phone_screen: "off"`
- **THEN** scrcpy starts with `--stay-awake`, or with `--stay-awake --turn-screen-off`

#### Scenario: Window mode
- **WHEN** Mirror runs with `window_mode` set to `"normal"`, `"always_on_top"`, or `"fullscreen"`
- **THEN** scrcpy starts without a window flag, with `--always-on-top`, or with `--fullscreen`
