---
type: integration
title: Running scrcpy processes
description: Safe resolution and lifecycle management for scrcpy subprocesses, including serialized per-device starts, Windows safeguards, launch observability, and shared phone audio.
tags: [scrcpy, subprocess, audio, windows, integration]
verified:
  - by: openwiki/0.11.0
    at: 2026-12-28T18:33:44.769Z
sources:
  - id: openwiki-source-4a3d45690a21402fbfefea2a
    resource: repo://descpy-api/src/descpy_api/api/lifespan.py
  - id: openwiki-source-13a7d8d5fb99a626acd3d5b0
    resource: repo://descpy-api/src/descpy_api/infrastructure/core/ending_with_sidecar.py
  - id: openwiki-source-e21e323675b8fa6c3ae79edd
    resource: repo://descpy-api/src/descpy_api/infrastructure/core/process_runner.py
  - id: openwiki-source-7fb5e19e1f80366ca749825a
    resource: repo://descpy-api/src/descpy_api/infrastructure/core/resolver.py
  - id: openwiki-source-3d092a4040b28c38b71fb40d
    resource: repo://descpy-api/src/descpy_api/infrastructure/scrcpy/adapter.py
  - id: openwiki-source-2319b5cdb197fef1df8b0063
    resource: repo://descpy-api/src/descpy_api/infrastructure/scrcpy/phone_sound.py
  - id: openwiki-source-220c9635dc33cf07172536eb
    resource: repo://descpy-api/src/descpy_api/infrastructure/scrcpy/start_queue.py
  - id: openwiki-source-befe2ca10213efb7a13cee61
    resource: repo://descpy-api/tests/test_audio_sound.py
generated: { by: "openwiki/0.11.0", at: "2026-12-28T18:33:44.769Z" }
---

# Running scrcpy processes

`ProcessRunner` is the tool-neutral boundary for resolving and running subprocesses. `ScrcpyAdapter` is the only scrcpy-specific launch boundary: it supplies the consistent adb environment, serializes starts for a device, applies the Windows-safe title rule, and coordinates shared sound. Do not bypass either abstraction to start scrcpy directly.

## Resolve binaries safely

`ProcessRunner.resolve()` delegates to [`resolve_tool`](../../descpy-api/src/descpy_api/infrastructure/core/resolver.py). A configured tools manifest is authoritative: the named entry must provide a usable file and there is no fallback to `PATH`. A relative manifest path is resolved relative to the manifest file. With no manifest, the runner resolves the tool from `PATH`.

Before a device operation, `ScrcpyAdapter` resolves both `scrcpy` and `adb`; this reports a missing binary before queueing a start. Every scrcpy process that connects to a device receives:

- `ADB` set to that resolved adb binary, so incompatible adb versions cannot stop each other's server and disrupt active mirrors.
- `SDL_WINDOWS_DETECT_DEVICE_HOTPLUG=0`. On Windows this prevents an SDL device-detection deadlock that can keep scrcpy alive after a failed connection.

## ProcessRunner responsibilities and Windows safeguards

The runner offers distinct execution models: `run` for bounded-duration commands, `run_bounded` for capped output, `stream` for decoded long-running output, `launch` for an accepted asynchronous launch, `launch_watched` for an initial-exit observation window, and `launch_owned` for a process that the sidecar must clean up.

All blocking process operations run in worker threads rather than `asyncio.create_subprocess_exec`; this avoids the Windows reload-loop limitation. Processes receive no stdin and Windows starts them with `CREATE_NO_WINDOW`. For unobserved launches, stdout and stderr go to `DEVNULL`, avoiding a full output pipe that could block scrcpy. A daemon reaper waits for each launched process, preventing zombies on POSIX while not keeping the sidecar alive.

A Windows `.bat` or `.cmd` tool is an additional command-injection boundary because `cmd.exe` reparses arguments. The runner rejects arguments containing command-special characters rather than altering a value such as a device serial. A window title is display text, so [`build_launch_args`](../../descpy-api/src/descpy_api/infrastructure/scrcpy/adapter.py) replaces those special characters with spaces before launching a batch-file scrcpy.

`launch_owned` assigns a Windows process to a job configured to terminate its members when the sidecar exits, including a crash. The job permits child breakaway: descendants are not killed, because one may be the adb server whose loss would close active windows. On non-Windows platforms, the caller is responsible for stopping an owned process before shutdown.

## Serialize all starts for a phone

Every device-facing scrcpy invocation—window launch, sound-only player, display or app listing—passes through the same `StartQueue`. scrcpy copies its server to one temporary file on the phone, then deletes it after the server starts. A concurrent launch can observe the file missing mid-copy and fail.

`StartQueue` has one async lock and last-start timestamp per serial. When the prior start is less than six seconds old, it waits until at least one second after that start and then asks adb to wait for `/data/local/tmp/scrcpy-server.jar` to disappear. The shell wait stops after roughly five seconds; an adb failure is logged and does not prevent the subsequent scrcpy attempt. The temporary-file path is tied to scrcpy 5.0, so review `WAIT_FOR_SERVER` whenever upgrading scrcpy.

## Shared phone sound

scrcpy captures whole-phone output, so several audible scrcpy instances for one phone would echo. `PhoneSound` owns at most one sound-only player per serial, shared by two forms of demand:

- a window whose options request phone output or playback audio; and
- **Audio**, which can request phone sound with no window at all.

Windows that request phone sound are launched with `--no-audio`; the shared player keeps the original audio options but runs with no video, window, or control and requires audio. A non-phone-audio window—for example microphone audio or Camera's default microphone source—does not enter this shared path.

```mermaid
flowchart TD
    Window["phone-audio window opens"] --> Demand
    Audio["Audio on without a window"] --> Demand
    Demand{"window count or Audio on"}
    Demand -->|yes and no claimed player| Starting["claim one player start"]
    Starting --> Player["one sound-only player per serial"]
    Player -->|capture evidence or ten-second fallback| Playing["Audio playing"]
    Demand -->|no| Stop["stop and forget player"]
    Player -->|exits| Ended["record end without restart"]
    WindowClose["window closes"] --> Demand
    AudioOff["Audio off"] --> Demand
```

This flowchart shows `PhoneSound` ownership per serial: either a window count or Audio state can maintain demand, but only one player can be starting or owned at a time.

The window count is incremented before its process starts, so an early exit cannot close an uncounted window. On the final window close, the player is stopped only if Audio is also off; turning Audio off likewise leaves sound running when a window still needs it. `close()` stops all players, clears the demand, and waits briefly for in-flight start tasks because cancelling one could lose a process started in a worker thread. The application lifespan invokes this cleanup after ending streams, while leaving windows open.

Audio initially reports `CONNECTING`. It becomes `PLAYING` only after `is_heard()` reports capture, or after the ten-second silent-start deadline while the player is still running; this is the fallback evidence for phones that do not report capture. A start failure is logged and, for Audio, recorded with its requested failure reason. When a player exits, `PhoneSound` records a disconnected, failed-to-start, or stopped result as appropriate and does **not** automatically restart it. A later window request can make another attempt; this prevents an invisible restart loop.

## Launch acceptance is not a usable session

`launch` means only that the operating system accepted creation of the process; it does not prove that scrcpy connected, created a usable window, or started sound. Sound startup is deliberately asynchronous so a window launch does not wait for it.

Camera uses `launch_watched` instead. It observes scrcpy for ten seconds and raises `ToolExecutionError` for a non-zero early exit; a process still running at the deadline remains running. This is stronger early-failure detection, not proof that every later camera or session operation will succeed.

## Verification

The behavior is exercised with real fake programs rather than mocked subprocess calls in [`test_process.py`](../../descpy-api/tests/test_process.py), and with fake shared players in [`test_phone_sound.py`](../../descpy-api/tests/test_phone_sound.py) and [`test_audio_sound.py`](../../descpy-api/tests/test_audio_sound.py). See [Testing and CI](../operations/testing.md) for the wider test workflow.

## Related pages

- [Sidecar architecture](../architecture/sidecar.md)
- [Talking to adb's server](adb-server.md)
- [Launching sessions](../workflows/launching-sessions.md)
- [Phone audio](../workflows/phone-audio.md)
- [Testing and CI](../operations/testing.md)
