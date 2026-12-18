# Design

## Context

See [proposal.md](proposal.md) for motivation and [specs/](specs/devices/spec.md) for requirements. What shapes the approach:

- The sidecar must not use asyncio subprocesses (ADR-0002), and the app must not run adb itself (ADR-0001).
- The app watches `devicesProvider` only while descpy is ready. A failed load checks health again.
- FastAPI 0.143 has server-sent events built in (`fastapi.sse`), including a `: ping` comment after 15 idle seconds.

Measured on 2026-12-18 on Windows 11 with adb 37.0.1, uvicorn 0.54.0 and a phone over Wi-Fi, using a separate adb server:

| Finding | Consequence |
|---|---|
| `adb track-devices -l` writes through a pipe at once: a disconnect arrived before `adb disconnect` had returned (30 ms). | No polling is needed. |
| Each message is a 4-digit hex length and then lines as in `adb devices -l`, without the header. On Windows the lines end in `\r\n`, but the length counts only `\n`. | Remove `\r` before reading lengths. |
| A connecting phone is `offline` for 45 ms before it is `device`. A disconnecting one is `offline` for 1 ms before it is gone. | Wait briefly before reporting a change. |
| When adb's server stops, the command ends with exit code 0. Starting it again also starts the server (2 s). The first message is then empty, and a Wi-Fi phone follows 0.7 s later. | Ending the stream and reconnecting is enough to recover. |
| An error raised in a dependency becomes a normal `503`, before the stream starts. Its cleanup runs when the client leaves. | Open the tracker in a dependency. |
| **uvicorn doesn't stop while a stream is open.** After SIGINT it was still running 8 s later, against 0.2 s without a stream. | Streams must end on shutdown (D4). |

## Goals / Non-Goals

**Goals:**
- One mechanism for every interruption: the stream ends, and the client opens a new one.
- A stream endpoint that the sessions feature can copy for its own events.

**Non-Goals:**
- One tracker shared by all clients, or a device registry in the sidecar.
- Incremental events ("added", "removed"). Every event is a full list.
- Event ids and replay. A new stream starts with the full list, so nothing is missed.

## Decisions

### D1. Server-sent events
The updates go one way, so plain HTTP is enough. `reject_web_pages`, the error mapping and `curl` work as for other endpoints. The result is recorded in a new ADR, because the sessions API needs the same.

*Alternatives:*
- WebSocket: two-way, and needs its own origin check and error handling.
- The app polls `GET /devices` every second: runs adb constantly, plus a name lookup for each phone, and the task asks for updates to be pushed.
- Long polling: needs versions of the list, for no gain.

### D2. One `adb track-devices -l` per stream
`tools/adb_tracker.py` holds the tracker, and `tools/adb.py` keeps parsing and names. The process is started with `Popen` as AGENTS.md asks: no window, `stdin` closed, `stderr` to `DEVNULL`, output through a pipe. A daemon thread reads the output, hands complete messages to the event loop, and waits for the process at the end, so no zombie remains.

Closing kills the process and returns without waiting for the thread.

`parse_devices()` is split so that both commands share the line parsing. A pure decoder turns bytes into messages and is tested with messages split at every position.

*Alternatives:*
- One shared tracker: saves a process per client, but needs reference counting and a fan-out. There is normally one client.
- adb's socket protocol: no child process, but ADR-0001 wraps the command-line tools.

### D3. From messages to events
1. After a message arrives, wait 200 ms and continue with the newest one. The wait isn't extended by further messages, so updates can't be held back.
2. Look up the names of ready devices, as `GET /devices` does. A name that was found is kept for as long as the device stays ready, so a change to one phone doesn't query the others again.
3. Send the list, unless it equals the last one sent.

A plugged-in phone therefore shows up after about 0.2 s plus one name lookup (0.5 s over Wi-Fi). A phone that doesn't answer the lookup delays an event by 2 s at most, the existing limit.

The list is sorted by serial in both endpoints. Sorting by name would move a row when its name becomes known.

A dependency opens the tracker and waits for the first message for up to 5 s, so `ToolUnavailableError` and `ToolExecutionError` become 503 and 502 as usual. Later failures, including unreadable output, are logged and end the stream.

### D4. End streams on shutdown
uvicorn waits for open responses before it runs the app's shutdown code, so that code is too late. `fastapi dev` and `fastapi run` have no option for uvicorn's shutdown timeout either.

`shutdown.py` therefore has a lifespan that wraps the handlers uvicorn installed for `SIGINT`, `SIGTERM` and, on Windows, `SIGBREAK`. The wrapper tells open streams to end and then calls the original handler. On exit it restores the originals. It does nothing outside the main thread, where Python doesn't allow signal handlers, as in `TestClient`. In a test, the sidecar stopped after 0.2 s with a stream open.

*Alternative:* replace uvicorn's own `handle_exit`, as `sse-starlette` does. Rejected: it patches a class that isn't ours.

### D5. App client
`SidecarApi.watchDevices()` returns a `Stream<List<Device>>` and replaces `fetchDevices()`, which nothing else uses. It ends in one of these ways:

| Cause | Result |
|---|---|
| Can't connect, connection breaks, no response headers within 10 s, or 45 s without any data | `SidecarUnreachableException` |
| The sidecar ends the stream | Stream is done |
| Error status, or an event that can't be read | `SidecarResponseException` |

Only `data:` lines and blank lines matter, so the client reads those itself, in a few lines. Comments count as a sign of life: 45 s is three missed pings. The request is an `AbortableRequest`, so canceling the subscription closes the connection even before the headers arrive.

### D6. App device state
`devicesProvider` becomes a `StreamProvider.autoDispose<DeviceList>`, where `DeviceList` has `devices` and `isReconnecting`. A small class in `core/devices/` keeps the connection and emits these values:

| Event | No list yet | List shown |
|---|---|---|
| List arrives | List | New list, no hint |
| Stream done or unreachable | Error, check health | Same list with `isReconnecting`, no health check |
| Error from the sidecar | Error, check health | Error, check health; the old list is dropped |

After every row but the first, it connects again one second later. Health is checked once per series of failures, not on every attempt. If health finds a problem, `canMirrorProvider` turns false, the provider is disposed, and the attempts stop.

It uses a `StreamController` with `onCancel`, not an `async*` function: canceling an `async*` stream that waits in `await for` takes effect only at the next event, which would leave a connection open after every refresh.

Refresh still invalidates the provider. It starts over with "no list yet", so a refresh while the service is down leads to the service-down view.

### D7. Selection
`selectedSerialProvider` becomes auto-disposed and listens to `devicesProvider`. It sets itself to null when the serial isn't in the list as a ready device, or when the list failed. `isReconnecting` keeps the devices, so the selection stays. `selectedDeviceProvider` is still derived from both.

### D8. Views
Each `DeviceTile` gets a `ValueKey` of its serial, so that rows keep their state when another is inserted above. "Reconnecting…" is a small text under the section title, in a live region. It doesn't move the refresh button, and it wraps in a narrow window.

### D9. Tests
- `fake_adb` gets a tracking mode: a Python script that writes messages when the test says so, and ends by itself after a limit. On Windows a `.cmd` file starts it, and killing that leaves the Python process for a moment. This is another reason why closing must not wait for the reader thread.
- `TestClient` can't read a stream that doesn't end. HTTP tests use a fake that ends. Leaving clients and shutdown are tested against a real uvicorn server in a subprocess or thread.
- App tests use a `FakeSidecarApi` with a stream that the test controls, and fake time for the delays.

## Risks / Trade-offs

- [The header still says "Ready" while "Reconnecting…" is shown, even if the service never comes back] → The task asks for a subtle hint. Refresh and Mirror both lead to the service-down view. DESCPY-14 will restart the service.
- [When adb's server restarts, a Wi-Fi phone is missing for about a second, and the selection is cleared] → That is what adb reports. It is rare, and waiting longer would delay every real change.
- [If the sidecar is killed, its adb tracker stays until the next device change, when writing fails] → ADR-0001 plans a Windows job object for the sidecar's children, which covers it.
- [Wrapping signal handlers depends on uvicorn installing its own before the app starts] → A test stops a real server with a stream open, so an upgrade that changes this fails in CI.
- [Open PR #9 also changes `AGENTS.md` and takes ADR number 0003] → This change uses 0004. Whichever merges second resolves a small conflict.
- [USB plug and unplug were not measured, only Wi-Fi] → The task list includes a check with a real USB phone.
