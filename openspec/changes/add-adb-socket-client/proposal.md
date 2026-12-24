## Why

The project owner mostly uses phones over Wi-Fi and wants pairing and discovery in descpy. adb's server pushes the wireless phones that it discovers over its local socket, while `adb help` lists only a command that prints them once. A client for that socket is the base for this, and it also makes today's adb calls faster.

## What Changes

- The sidecar talks to adb's server over its local socket to list and follow devices, to read a phone's name and Android version, to find sleeping apps, and to wait for the last start of scrcpy.
- The adb program is still used to start its server, for the version check in `GET /health`, and to read app icons. scrcpy keeps using it as before.
- Following devices no longer needs a running `adb track-devices` process per client.
- Nothing changes for users or API clients, except that device lists and names arrive a little sooner.

Measured on Windows 11 with adb 37.0.1 and one phone over Wi-Fi, 20 runs each:

| Call | adb program | Socket |
|---|---|---|
| List devices | 56 ms | 1 ms |
| Android version | 97 ms | 36 ms |
| Name and version, side by side | 101 ms | 43 ms |

Out of scope:
- Discovering, pairing, connecting and disconnecting wireless phones. That is the next change.
- Faster starts of Mirror, Dex, Camera and apps. scrcpy makes its own adb calls.
- One device tracker for several clients, and fewer lookups.
- App icons, which keep using the adb program.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `devices`: failures of adb's server count like failures of the adb program, a server that stopped is started again by the next request, and leaving a stream ends its tracking, whether that is a process or a connection.
- `api-architecture`: one client owns the connection to adb's server and turns its failures into domain errors, as `ProcessRunner` does for processes.

## Impact

- **Sidecar**: a new `infrastructure/adb/server.py`. `adapter.py`, `tracker.py`, `devices.py` and `sleeping_apps.py` use it, and so does `ScrcpyAdapter` where it calls adb. `api/deps.py` builds it.
- **API**: no change to requests, responses or status codes.
- **App**: no code change.
- **Tests**: `fake_adb` gets a fake server next to the fake program.
- **Dependencies**: none.
- **Docs**: ADR-0015, `AGENTS.md`, `descpy-api/ARCHITECTURE.md` and `descpy-api/README.md`.
