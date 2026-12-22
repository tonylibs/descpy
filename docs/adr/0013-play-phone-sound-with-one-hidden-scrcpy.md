# ADR-0013: Play a phone's sound with one hidden scrcpy

**Date**: 2026-12-23
**Status**: accepted
**Deciders**: Project owner; Claude Code (proposal, measurements)

## Context

scrcpy captures the sound of the whole phone. If several scrcpy windows of one phone have sound on, each plays all of it, and the user hears an echo. The Apps feature makes several windows the normal case. scrcpy offers no way to turn sound on or off in a running window.

## Decision

The sidecar opens every Mirror, Dex and app window without sound, and plays the sound of each phone with one additional scrcpy that has no window. It runs while a window that wants sound is open. On Windows, it belongs to a job object of the sidecar, so that it can't outlive it.

## Alternatives Considered

### Alternative 1: The first window has the sound, and later ones are silent
- **Pros**: No additional process. A small change.
- **Cons**: When that window is closed, the sound moves to the phone although others are open. The app has to explain silent windows. After a restart of the sidecar, old windows cause an echo again.
- **Why not**: The project owner wants the sound to stay on the PC.

### Alternative 2: Restart a window with sound when the one that had it closes
- **Pros**: The sound stays on the PC without an additional process.
- **Cons**: The window closes and opens again, and its app ends.
- **Why not**: It interrupts the user's work.

### Alternative 3: Let the user turn sound on or off per window
- **Pros**: No tracking of windows.
- **Cons**: The echo stays the default, and the choice can't be changed while a window is open.
- **Why not**: It leaves the problem to the user.

## Consequences

### Positive
- The sound plays once, whichever window is closed.
- Windows that are left from before a restart of the sidecar can't echo.

### Negative
- One more scrcpy process per phone, and one more connection to it.
- The sound of the first window begins a second or more after its picture.
- The sidecar has to know when windows close.

### Risks
- **The sound goes on without a window**: the job object ends it with the sidecar on Windows, and the sidecar ends it when it stops. On other platforms, a crash of the sidecar can leave it running.
- **The job object also ends an adb server that the hidden scrcpy started**, and with it all windows. Mitigation: `JOB_OBJECT_LIMIT_SILENT_BREAKAWAY_OK` keeps children of the hidden scrcpy out of the job.

## Validation

Measured on Windows 11 with scrcpy 5.0 and an Android 16 emulator on 2026-12-23. A silent window and a hidden scrcpy ran side by side, and the hidden one recorded the phone's output. After their parent process was killed, the hidden one and its server on the phone were gone within two seconds, and the window stayed open.
