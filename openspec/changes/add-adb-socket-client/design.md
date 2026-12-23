## Context

Every adb call starts the adb program, which connects to adb's server on `127.0.0.1:5037`, asks one question and ends. The server does the work and stays running. The program is needed only to start it.

The protocol is small: a request is a four-digit hex length and a service name, and the answer is `OKAY` or `FAIL` with a message, followed by data. `TrackDecoder` already reads the format of device lists.

Tried on Windows 11 with adb 37.0.1, a private server port and a phone over Wi-Fi, on the selector and the proactor event loop:

| Fact | Result |
|---|---|
| Connecting while no server runs | fails after 2.0 s, not at once |
| `adb start-server` | 2.1 s if none runs, 45 to 48 ms otherwise |
| `host:track-devices-l` | same lists as `adb track-devices -l` |
| Server stops while following | the connection is reset |
| `shell,v2` | exit status 0 and 7 arrive as such |
| `shell` (older phones) | error texts are mixed into the output, no exit status |
| Phone that isn't attached | `FAIL` with a message that contains the serial |
| 2,000 short connections with AdGuard's "Filter localhost" on | none reset; 16 to 37 of 100 HTTP requests failed before and after them |

ADRs that apply: 0001 (the sidecar owns adb; its ban covers only scrcpy's protocol), 0002 (process calls in threads), 0003 (`SCRCPY_ENV`), 0005 (event streams), 0006 (layers, tools stay command-line based) and 0012 (the job object). ADR-0015 was accepted with this change.

## Goals / Non-Goals

**Goals:**
- One small client that later wireless actions can use.
- The same results, errors and time limits as today.

**Non-Goals:**
- A general adb library: no file transfer, port forwarding or interactive shell.
- Wireless actions, shared tracking, or changes to scrcpy's use of adb.
- App icons. `app_icons.py` puts package names into its command and limits the size of the output, which the client doesn't need for anything else. It keeps using `ProcessRunner.run_bounded`, and can move later.

## Decisions

### 1. An own client on plain sockets

`AdbServer` in `infrastructure/adb/server.py` offers three things: ask a host service, run a shell command on a phone, and follow a service that keeps sending. It uses the socket methods of the event loop (`sock_connect`, `sock_recv`, `sock_sendall`), so it needs neither a process nor a thread per call. ADR-0002 isn't affected: only starting processes fails on some event loops.

Alternatives considered:
- *asyncio's streams*, the first plan. Closing one can fail on the proactor event loop (decision 6).
- *`adbutils` 2.12.0.* Its tracking leaves out the model, reports differences and blocks. It can also pick another adb than the bundled one, and adds four packages.
- *Keep the adb program.* Works for pairing, but discovery would have to poll.

### 2. The bundled adb starts the server

- **Opening a device stream runs `adb start-server` first.** Like every adb command today, it starts a missing server and replaces one of another version, which might not know `track-devices-l`. It costs about 50 ms per stream.
- **Any other call connects directly.** If there is no connection within half a second, or it is refused, the client runs `adb start-server` and tries again once. Waiting for the refusal would cost 2 seconds on Windows. Together with a cold start, this stays below the 5 seconds that listing may take.

The program is found first, as today, so a missing adb still gives `503` even if a server runs. The adb server stays in the job object of ADR-0012, because the sidecar still starts it.

Calls other than opening a stream no longer replace a server of another version. scrcpy still does so when it starts.

### 3. Same port as the adb program

The client reads `ANDROID_ADB_SERVER_PORT`, as adb does, and uses 5037 without it. The release smoke test and scrcpy depend on both using the same server. It connects to `127.0.0.1` only. adb's other settings for a server elsewhere aren't supported.

### 4. Shell commands keep their exit status

The client asks the server for the phone's features (`host:transport:<serial>`, then `host:features`), and uses `shell,v2` if the phone has it. It then returns only the standard output, and a status other than 0 is a failure. Phones without it (Android 6 and older) get `shell`, which has no status. The adb program behaves the same way.

Shell commands stay constants in the code. A serial is sent as part of a service name with a length in front, so it can't add a second request, and a name too long for the four digits is refused. The other way to ask, `host-serial:<serial>:features`, isn't used: with a made-up serial it forwarded a port on a real adb server. No endpoint passes on a command.

### 5. Failures become the same domain errors

- adb can't be found or started: `ToolUnavailableError`, so `503`.
- `FAIL`, a time limit, a lost connection or an unreadable answer: `ToolExecutionError`, so `502`.

The messages are fixed texts that name the action. The message after `FAIL` can contain a serial, so it goes only to the log. `FAIL` can also come after a first `OKAY`: a pairing request that couldn't reach its address did that. The client therefore checks for it where a service answers twice.

A lost connection ends a device stream, and the client of the API connects again, as today.

### 6. Repeat a request once after a reset

All requests of this change only read or wait, so the client repeats one whose connection was reset. Later actions that change something must be able to switch this off.

This wouldn't be enough if a filter reset many connections, as AdGuard's "Filter localhost" does with short HTTP requests (README, "Reset connections on Windows"). It was therefore tested on 2026-12-23 with that setting on, before anything was built. None of 1,800 requests to adb's server on both event loops and 200 shell commands on a phone over Wi-Fi was reset, and an idle connection that follows devices stayed open for the 8 seconds that it was watched. HTTP requests between two plain sockets, sent before and after as a control, failed in 16 to 37 of 100 cases, so the filter was active. The adb program had no failure in 30 calls either.

On the proactor event loop, asyncio logged `WinError 10022` when it closed some connections, although every answer had arrived. Its transport calls `shutdown()` before `close()`; that call fails if the other side has already left, and the socket is then never closed. It happened on `::1` too, so AdGuard only makes it more frequent. The client therefore uses plain sockets, and 1,000 requests and 40 shell commands to adb's server on both loops had neither a reset nor an error. The frozen sidecar listed a fake phone 300 times without an error, with "Filter localhost" on and the installed adb.

In that run a list took 17 ms and the adb program 106 ms. Both are slower than in the proposal. The time passes while waiting for the server's `OKAY`; why was not examined.

### 7. Tests use a fake server

A fake adb server on a free port of `::1` answers the services with what a test prepared, including `FAIL`, resets, half answers and silence. `fake_adb` keeps its arguments, so most tests don't change. The fake program answers `version` and `start-server`. On `127.0.0.1`, AdGuard reset up to one in eight connections to this server, though none to adb's own. Integration tests compare the client with the real adb program, with a fake phone attached to a real adb server, so they also run without a phone.

## Risks / Trade-offs

- **AdGuard resets the connections.** → Tested with none reset (decision 6). The frozen `descpy-api.exe` is another program to AdGuard than `python.exe`, so it was checked once more with the frozen build: no failure in 300 lists.
- **descpy owns protocol code.** → It is small, the services have been stable for years, and the bundled adb is pinned. An integration test covers each service that is used.
- **Another program listens on the port.** → Its answer is unreadable, which gives `502`.
- **A cancelled shell command may go on running on the phone.** → The same is true today. The only one that waits ends by itself after about 5 seconds.
- **Large change to the test fixtures.** → Move one call at a time, with all tests passing after each.

## Migration Plan

Nothing is stored, and the API stays the same. The calls move one after another, the tracker last. Going back to an older version needs no steps.

Archive `add-camera-feature` and `add-apps-grid` first. They describe the Android version and the sleeping apps that this change reads in another way.

## Open Questions

None.
