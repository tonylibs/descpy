# ADR-0005: Push sidecar events to clients with server-sent events

**Date**: 2026-12-19
**Status**: accepted
**Deciders**: Project owner; Claude Code (measurements)

## Context

The app has to follow device changes without user action (DESCPY-3), and the sessions API will need to report session changes the same way. The sidecar already learns about device changes at once: `adb track-devices -l` writes a new list through a pipe within milliseconds. The updates go only from the sidecar to its clients, and every endpoint must reject web pages (`reject_web_pages`).

Measured on Windows 11 with uvicorn 0.54.0: while one streaming response is open, uvicorn doesn't stop after `SIGINT`. It waits for open responses before it runs the app's shutdown code, and `fastapi dev` and `fastapi run` have no option for its shutdown timeout. With one open app, the sidecar could therefore neither reload during development nor stop.

## Decision

Push events as server-sent events over a normal `GET` request, using FastAPI's built-in `EventSourceResponse`. Every event carries a complete state, not a difference, so a client that reconnects only needs the first event. An error that happens before the stream starts gets a normal status code from a dependency, and a stream that fails later simply ends. The client then reconnects.

The sidecar ends its open streams when it receives `SIGINT`, `SIGTERM` or, on Windows, `SIGBREAK`, by wrapping the handlers that uvicorn installs (`shutdown.py`).

## Alternatives Considered

### Alternative 1: WebSocket
- **Pros**: two-way; a common choice.
- **Cons**: needs its own origin check, error mapping and client library. Nothing has to go from the client to the sidecar.
- **Why not**: more moving parts for one-way updates.

### Alternative 2: The app polls `GET /devices`
- **Pros**: no new endpoint.
- **Cons**: runs adb and a name lookup per phone every second, and still lags by up to the interval.
- **Why not**: wasteful, and the sidecar already gets changes pushed by adb.

### Alternative 3: Patch uvicorn's `Server.handle_exit`, as `sse-starlette` does
- **Pros**: no signal handling of our own.
- **Cons**: changes a class we don't own.
- **Why not**: wrapping the installed handler uses only the public `signal` API.

## Consequences

### Positive
- Plain HTTP: `curl -N` works, and the web page check and the error mapping apply unchanged.
- One recovery path for everything: when the sidecar or adb restarts, the stream ends and the client opens a new one.
- The sessions API can stream its events the same way.

### Negative
- Each open stream runs its own `adb track-devices` process. (Since [ADR-0015](0015-talk-to-the-adb-server-over-its-socket.md), it has its own connection to adb's server instead.)
- Full lists are sent even when one field changes. They are small.

### Risks
- The shutdown fix relies on uvicorn installing its signal handlers before the app's lifespan starts. A test stops a real server with an open stream, so a change in uvicorn fails CI.
- If the sidecar is killed, a tracker stays until its next write fails. The Windows job object planned in ADR-0001 covers this.
