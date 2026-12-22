## ADDED Requirements

### Requirement: Play a phone's sound once
While at least one window that wants sound is open on a device, the sidecar SHALL play the sound of that device with exactly one scrcpy that has no window. That scrcpy SHALL start with `--serial=<serial>`, `--no-video`, `--no-window` and `--no-control`, plus the audio options of the window that it was started for. Every window that wants sound SHALL start with `--no-audio` and without other audio options. A window wants sound if it would otherwise play the output of the phone.

#### Scenario: First window
- **WHEN** an app is opened on `1A2B3C4D` and no other window is open there
- **THEN** its window starts with `--no-audio`, and then one scrcpy starts with exactly `--serial=1A2B3C4D`, `--no-video`, `--no-window` and `--no-control`

#### Scenario: More windows
- **GIVEN** a window with sound is open on a device and its sound is playing
- **WHEN** Mirror, Dex or another app is opened on it
- **THEN** the new window starts with `--no-audio`, and no second scrcpy for sound starts

#### Scenario: Two windows at nearly the same time
- **WHEN** two windows that want sound are opened on a device before its sound plays
- **THEN** only one scrcpy for sound starts

#### Scenario: Two devices
- **WHEN** a window that wants sound is opened on each of two devices
- **THEN** each device gets a scrcpy for its own sound, and closing the window of one doesn't end the sound of the other

#### Scenario: Window without sound
- **WHEN** Mirror runs with `audio: false` and no other window is open
- **THEN** no scrcpy for sound starts, and the phone plays its own sound

### Requirement: Keep the sound until the last window closes
The sidecar SHALL end the scrcpy for sound when the last window that wants sound on that device has ended. The phone then plays its own sound again.

#### Scenario: One of two windows closes
- **GIVEN** two windows that want sound are open on a device
- **WHEN** either of them is closed, including the one opened first
- **THEN** the sound keeps playing on the PC without a break

#### Scenario: Last window closes
- **WHEN** the last window that wants sound is closed
- **THEN** the scrcpy for sound ends, even if a window without sound is still open

#### Scenario: Next window
- **GIVEN** the sound of a device ended with its last window
- **WHEN** another window that wants sound is opened
- **THEN** a new scrcpy for sound starts

### Requirement: Don't let failures affect other windows
Starting the sound SHALL NOT delay the response to the request, and its failure SHALL be logged without failing the request. A window that can't start or ends early SHALL no longer count as open.

#### Scenario: Window can't start
- **WHEN** the scrcpy of a window can't be started
- **THEN** the request fails as before, and no scrcpy for sound starts for it

#### Scenario: Window ends before the sound starts
- **WHEN** the only window of a device ends before its sound was started
- **THEN** no scrcpy for sound starts

#### Scenario: Sound can't start
- **WHEN** the scrcpy for sound can't be started
- **THEN** the window stays open, a warning is logged, and the next window that wants sound tries again

#### Scenario: Sound ended by itself
- **GIVEN** the scrcpy for sound ended while a window was still open
- **WHEN** the next window that wants sound is opened
- **THEN** a new scrcpy for sound starts

### Requirement: End the sound with the sidecar
The scrcpy for sound SHALL end when the sidecar is stopped. On Windows it SHALL also end when the sidecar crashes or is killed. Windows SHALL stay open in both cases. Because they have no sound of their own, windows that were opened before a restart SHALL NOT cause an echo afterwards.

#### Scenario: Sidecar is stopped
- **WHEN** the sidecar stops while the sound of a device is playing
- **THEN** the scrcpy for sound ends, and the windows stay open

#### Scenario: Sidecar is killed on Windows
- **WHEN** the process of the sidecar is killed
- **THEN** Windows ends the scrcpy for sound, and the windows stay open

#### Scenario: Window after a restart
- **GIVEN** a window is still open from before the sidecar was restarted
- **WHEN** another window that wants sound is opened
- **THEN** the sound plays once

### Requirement: Leave the microphone alone
Camera SHALL play the phone's microphone in its own window, SHALL NOT start or keep the scrcpy for sound, and SHALL NOT be silenced by it.

#### Scenario: Camera next to an app
- **GIVEN** an app is open and the sound of the phone is playing
- **WHEN** Camera is opened with `microphone: true`
- **THEN** Camera's scrcpy starts without `--no-audio`, and the sound of the phone keeps playing
