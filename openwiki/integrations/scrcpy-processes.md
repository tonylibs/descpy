---
type: integration
title: Running scrcpy processes
description: How the sidecar finds, starts, watches and stops scrcpy, why starts on one device are queued, how phone sound is shared, and the Windows hazards behind the rules.
tags: [scrcpy, subprocess, audio, windows, integration]
verified:
  - by: openwiki/0.11.0
    at: 2026-12-28T07:31:24.357Z
sources:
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
generated: { by: "claude-code", at: "2026-12-28T07:31:24.357Z" }
---

# Running scrcpy processes

Two classes carry the rules here. `ProcessRunner` starts any program and knows no specific tool. `ScrcpyAdapter` starts every scrcpy that connects to a device. Going around either one brings back problems that are already solved.

## Finding the binaries

`resolve_tool` looks up `scrcpy` and `adb`:

- With a manifest (`DESCPY_TOOLS_MANIFEST`), only the manifest counts. There is **no fallback to `PATH`**, and relative paths start at the manifest's folder.
- Without one, `PATH` is searched.

## ProcessRunner

| Method | Use |
|---|---|
| `run` | A short command with a timeout; returns its output |
| `run_bounded` | The same with a limit on output size |
| `launch` | Start and do not wait |
| `launch_watched` | Start, and report the exit code if it ends within some seconds |
| `launch_owned` | Start a process that must not outlive the sidecar |
| `stream` | Follow the output of a long-running process |

Rules that hold for all of them:

- Blocking calls run in worker threads. `asyncio.create_subprocess_exec` must not be used: it raises `NotImplementedError` under the `fastapi dev` reload loop on Windows, and unit tests do not catch that (ADR-0002).
- A daemon thread waits for every started process, or it would stay a zombie on POSIX.
- Input is closed, and on Windows no console window appears.
- Output of launched windows is discarded, as a full pipe would block them.

### Batch files

If the tool is a `.bat` or `.cmd` file, Windows runs it with cmd.exe, which reads the arguments as commands again. The runner refuses arguments with special characters in that case. It does not alter them, because an argument can name a device. A window title is only text, so `build_launch_args` replaces such characters in it with spaces.

## Environment of scrcpy

- `SDL_WINDOWS_DETECT_DEVICE_HOTPLUG=0`: without it, scrcpy can hang on Windows instead of exiting after a failed connection (ADR-0003).
- `ADB` is set to the sidecar's own adb. Two adb versions stop each other's server, which would end running mirrors.

## One start at a time per device

Every scrcpy that connects, even to list something, copies its server to the same file on the phone and deletes it once the server runs. A second scrcpy that starts in between finds no file and fails.

`StartQueue` holds a lock per serial. If the last start was less than 6 seconds ago, it waits until at least 1 second has passed since then, and then until the file is gone. That check is a shell loop on the phone which ends by itself after about 5 seconds. If the check fails, scrcpy is started anyway.

The file's path belongs to scrcpy 5.0, so check `WAIT_FOR_SERVER` on every scrcpy upgrade.

## Phone sound

scrcpy captures the sound of the whole phone, so two windows with sound would give an echo (ADR-0013). `ScrcpyAdapter.launch` therefore:

1. Opens each window that wants sound with `--no-audio`.
2. Counts the open windows per phone.
3. Starts one hidden scrcpy that only plays sound, if none is running.
4. Stops it when the last window closes.

A failure to play sound is only logged, since the window is already open. The next window tries again.

The hidden process must not outlive the sidecar, because nobody could see or close it. On Windows a job object ends it even after a crash. That job leaves out the process's own children, as one could be the adb server. When the sidecar stops normally, its lifespan stops the sound.

Microphone sound, as Camera uses it, does not take this path.

## Results of a launch

`launch` returns once the process has started. Whether scrcpy connected is not known. Camera uses `launch_watched`, which waits up to 10 seconds and turns an early exit with a non-zero code into an error, because a camera that cannot be opened fails late.

## Tests

`tests/conftest.py` writes real fake programs instead of mocking `subprocess`, so tests cover actual process behavior. See [Testing and CI](../operations/testing.md).

Related: [Launching sessions](../workflows/launching-sessions.md), [Talking to adb's server](adb-server.md).
