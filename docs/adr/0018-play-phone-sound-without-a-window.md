# ADR-0018: Play a phone's sound without a window

**Date**: 2026-12-28
**Status**: accepted
**Deciders**: Project owner (requirement); Claude Code (proposal, measurements)

## Context

[ADR-0013](0013-play-phone-sound-with-one-hidden-scrcpy.md) plays the sound of a phone with one hidden scrcpy, and only while a window that wants sound is open. Its first risk is sound that goes on without a window. The Audio mode wants exactly that: the user turns the sound on and off, and sees no window. A second player next to the one for windows would give an echo.

## Decision

The one hidden scrcpy of a phone runs while a window that wants sound is open **or Audio is on**. `PhoneSound` stays its only owner. It also keeps the state of Audio (off, connecting, playing, or ended with a reason), and clients follow that state. The player starts with `--require-audio`, and never restarts by itself after it ended.

This changes one rule of ADR-0013. The rest of it stays in force.

## Alternatives Considered

### Alternative 1: A second hidden scrcpy for Audio
- **Pros**: `PhoneSound` stays as it is.
- **Cons**: Two players of the same sound give an echo as soon as a window is open.
- **Why not**: It brings back the problem that ADR-0013 solved.

### Alternative 2: Hand the sound over between Audio and windows
- **Pros**: Each has a simple player of its own.
- **Cons**: The sound breaks off for seconds at each handover.
- **Why not**: The owner wants no break.

### Alternative 3: The app keeps the state
- **Pros**: No new event stream.
- **Cons**: The app can't see the player end, and other clients of the sidecar would have no state at all.
- **Why not**: The sidecar owns scrcpy sessions (ADR-0001).

## Consequences

### Positive
- Windows and Audio can start and stop in any order without an echo or a break.
- "Sound is on" follows from evidence, and the user learns why the sound ended.
- A phone that refuses its sound no longer leaves a silent process behind.

### Negative
- Sound can play while nothing on the screen shows it, if the user goes to another mode.
- The state depends on the text of `dumpsys audio`, with a delay of 10 seconds if that can't be read.

### Risks
- **The sound goes on after descpy is gone**: the job object of ADR-0012 and ADR-0013 ends the player on Windows, and the sidecar ends it when it stops.
- **A new Android version changes `dumpsys`**: only the time until "Sound is on" gets longer.

## Validation

Measured on Windows 11 with scrcpy 5.0 and an Android 16 emulator on 2026-12-28. The phone showed the capture about 3 seconds after the start. A lost connection ended scrcpy with exit code 2. That scrcpy keeps running in silence without `--require-audio` was read in its source, not measured.
