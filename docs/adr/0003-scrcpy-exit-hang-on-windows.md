# ADR-0003: Do not rely on scrcpy exiting after a failed connection

**Date**: 2026-12-18
**Status**: accepted
**Deciders**: Project owner; Claude Code (investigation)

## Context

ADR-0001 takes session state from scrcpy's exit codes. On Windows, scrcpy 5.0 often never exits when the connection fails quickly, for example because the device is not attached. The exit code never arrives, and each failed mirror leaves a process behind.

The cause is a deadlock in SDL and the Windows C runtime while scrcpy exits:

1. scrcpy initializes SDL video before it knows whether the connection works. SDL then starts a thread that lists keyboards and mice.
2. The connection fails, and scrcpy exits while that thread is still working. `SDL_Quit` runs from `atexit`, so it holds the C runtime's exit lock while it waits for the thread.
3. The thread makes Windows load `WINTRUST.dll`, whose initializer needs the same lock.

scrcpy 5.1 still runs `SDL_Quit` from `atexit`, and SDL's thread code is unchanged in the version it ships. Linux has neither the thread nor the lock.

## Decision

Start every scrcpy with the environment variable `SDL_WINDOWS_DETECT_DEVICE_HOTPLUG=0`, so that SDL does not list the devices.

Exit codes remain the source of a session's final state, but a process that has not exited is not evidence of a working mirror. The planned sessions API therefore:

- checks that the device is attached before it starts scrcpy;
- keeps a session in a starting state until there is positive evidence of a connection;
- kills scrcpy and records a failed initial connection if scrcpy prints `Server connection failed` and is still running 5 seconds later. scrcpy has finished its own cleanup by then. This is the only log line that may affect session state. To see it, the sessions API must capture scrcpy's output and keep reading it. Launches discard the output today.

## Alternatives Considered

### Alternative 1: Only a startup timeout
- **Pros**: No environment variable and no log reading.
- **Cons**: A slow wireless connection looks the same as a hang.
- **Why not**: It would kill working sessions.

### Alternative 2: Upgrade to scrcpy 5.1
- **Pros**: No workaround in descpy.
- **Cons**: The code involved is unchanged.
- **Why not**: It is not expected to fix the hang. The 5.1 binary was not tested.

## Consequences

### Positive
- A failed connection ends with exit code 1 and leaves no process behind.

### Negative
- SDL cannot name keyboards and mice or tell them apart. scrcpy 5.0 does not use this information.
- The sessions API will depend on one scrcpy log line as a backstop.

### Risks
- **An SDL upgrade drops or renames the variable**: run `uv run pytest -m integration` on Windows for each scrcpy upgrade. CI installs scrcpy only on Linux, so it does not catch this.

## Validation

Measured on Windows 11 with scrcpy 5.0 and a serial that was not attached. "Hang" means still running after at least 4 seconds.

| Launch | Hangs |
|---|---|
| Output discarded and no console, like the sidecar | 41 of 49 |
| The same, with the variable set to `0` | 0 of 37 |
| Connection failure delayed by 50 ms or more | 0 of 120 |

In a hung process, the SDL thread was waiting for a lock in `msvcrt.dll` that the main thread owned.
