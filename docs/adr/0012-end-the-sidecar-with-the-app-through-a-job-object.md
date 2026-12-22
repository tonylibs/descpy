# ADR-0012: End the sidecar with the app through a Windows job object

**Date**: 2026-12-22
**Status**: accepted
**Deciders**: Project owner; Claude Code (measurements)

## Context

[ADR-0001](0001-scrcpy-cli-launcher-with-flutter-and-python-sidecar.md) makes Flutter the owner of the sidecar process and names orphaned processes as a risk. It suggests three mitigations without choosing between them: the sidecar exits on stdin EOF, a kill-on-close job object, and a single app instance. The app now starts the sidecar itself (DESCPY-14), and nothing may stay running after the app is closed, killed or crashes. That includes scrcpy windows, which the sidecar starts and doesn't track.

All descpy processes in a Windows session share one adb server. Whoever stops that server ends every mirror that uses it.

## Decision

On Windows, the app's runner puts its own process in a job object with `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE` before anything else starts, and keeps the only handle. Every process that the app or the sidecar starts belongs to the job, and Windows ends them all when the app ends. The sidecar doesn't watch its parent, and the app doesn't ask it to stop.

A release build runs once per Windows session. A second launch shows the first window and exits.

## Alternatives Considered

### Alternative 1: The sidecar exits on stdin EOF
- **Pros**: Works on every platform. Allows a graceful stop.
- **Cons**: Depends on the sidecar still working, needs a watcher thread, and doesn't stop scrcpy or adb.
- **Why not**: It fails in the cases that matter most, and the job object is needed for scrcpy anyway.

### Alternative 2: Dart adds the sidecar to a job after starting it
- **Pros**: Only the sidecar and its children are in the job.
- **Cons**: Needs FFI calls to Windows, and a crash between the two steps leaves an orphan.
- **Why not**: More code for a weaker guarantee.

### Alternative 3: Each app window has its own sidecar
- **Pros**: No check for a second launch.
- **Cons**: Closing the app that started the adb server ends the other app's mirrors.
- **Why not**: Two windows would break each other.

## Consequences

### Positive
- Windows guarantees the cleanup, even if the app or the sidecar hangs or crashes.
- If only the sidecar crashes, running mirrors stay open while it is restarted.
- An adb server that descpy started ends with it. One that was already running is not in the job and stays.

### Negative
- The sidecar and scrcpy are always ended hard. A feature that must finish its work, such as recording to mp4, has to stop its processes before the app closes.
- The code is in the C++ runner, where only a release smoke test covers it.
- macOS and Linux need another mechanism.

### Risks
- **Programs opened from the app close with it**, for example a browser that wasn't running yet. Mitigation: nothing opens one today. A feature that does must start it outside the job.
- **The job can't be created**: the app continues without it. Mitigation: Windows 8 and later support nested jobs, so this isn't expected, and the release smoke test fails if the sidecar outlives the app.

## Validation

Measured on Windows 11 on 2026-12-22. A process put itself in such a job, then started a child, a grandchild and an adb server on a private port. After the process was killed, all three were gone within a second.
