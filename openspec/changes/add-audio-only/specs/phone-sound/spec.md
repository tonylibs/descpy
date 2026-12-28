## MODIFIED Requirements

### Requirement: Play a phone's sound once
While at least one window that wants sound is open on a device, or Audio is on for it, the sidecar SHALL play the sound of that device with exactly one scrcpy that has no window. That scrcpy SHALL start with `--serial=<serial>`, `--no-video`, `--no-window`, `--no-control` and `--require-audio`, plus the audio options of the window that it was started for, if any. Every window that wants sound SHALL start with `--no-audio` and without other audio options. A window wants sound if it would otherwise play the output of the phone.

#### Scenario: First window
- **WHEN** an app is opened on `1A2B3C4D` and no other window is open there
- **THEN** its window starts with `--no-audio`, and then one scrcpy starts with exactly `--serial=1A2B3C4D`, `--no-video`, `--no-window`, `--no-control` and `--require-audio`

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
- **WHEN** Mirror runs with `audio: false`, no other window is open and Audio is off
- **THEN** no scrcpy for sound starts, and the phone plays its own sound

#### Scenario: Audio is turned on while a window plays the sound
- **GIVEN** a window with sound is open on a device and its sound is playing
- **WHEN** Audio is turned on for that device
- **THEN** the same scrcpy keeps playing without a break, and no second one starts

#### Scenario: Window opens while Audio is on
- **GIVEN** Audio is on for a device
- **WHEN** a window that wants sound is opened on it
- **THEN** the window starts with `--no-audio`, and no second scrcpy for sound starts

### Requirement: Keep the sound until the last window closes
The sidecar SHALL end the scrcpy for sound when no window that wants sound is open on that device any more and Audio is off for it. The phone then plays its own sound again.

#### Scenario: One of two windows closes
- **GIVEN** two windows that want sound are open on a device
- **WHEN** either of them is closed, including the one opened first
- **THEN** the sound keeps playing on the PC without a break

#### Scenario: Last window closes
- **GIVEN** Audio is off
- **WHEN** the last window that wants sound is closed
- **THEN** the scrcpy for sound ends, even if a window without sound is still open

#### Scenario: Last window closes while Audio is on
- **GIVEN** Audio is on for a device and a window with sound is open on it
- **WHEN** the window is closed
- **THEN** the sound keeps playing without a break

#### Scenario: Audio is turned off while a window is open
- **GIVEN** Audio is on for a device and a window with sound is open on it
- **WHEN** Audio is turned off
- **THEN** the sound keeps playing for the window, and ends when the window is closed

#### Scenario: Next window
- **GIVEN** the sound of a device ended with its last window
- **WHEN** another window that wants sound is opened
- **THEN** a new scrcpy for sound starts

## ADDED Requirements

### Requirement: Notice that the sound ended
The sidecar SHALL notice when the scrcpy for sound ends by itself, and when the phone refuses to share its sound. In both cases it SHALL NOT start another one by itself.

#### Scenario: Phone refuses its sound
- **WHEN** the phone doesn't let scrcpy capture its sound
- **THEN** the scrcpy for sound ends instead of running in silence

#### Scenario: Player ends while a window is open
- **GIVEN** a window with sound is open and Audio is on
- **WHEN** the scrcpy for sound ends by itself
- **THEN** Audio is reported as ended, the window stays open, and no other scrcpy for sound starts until the user turns Audio on or opens another window with sound
