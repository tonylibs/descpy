---
type: workflow
title: Live device tracking
description: Traces attached-device state from adb tracking through the sidecar SSE endpoint to Flutter monitoring, target selection, reconnection, and feature readiness.
tags: [devices, adb, sse, flutter, workflow]
verified:
  - by: openwiki/0.11.0
    at: 2026-12-28T18:33:44.769Z
sources:
  - id: openwiki-source-ec358c4ce6937a1f4a9ed870
    resource: repo://descpy-api/src/descpy_api/api/routers/devices.py
  - id: openwiki-source-a0c75e3d859f863100bef99d
    resource: repo://descpy-api/src/descpy_api/infrastructure/adb/adapter.py
  - id: openwiki-source-2afaccf5d5ba7d6af2e738b0
    resource: repo://descpy-api/src/descpy_api/infrastructure/adb/tracker.py
  - id: openwiki-source-583dce867e506b6274c0d85c
    resource: repo://descpy-app/lib/core/application/device_monitor.dart
  - id: openwiki-source-47784f92107ec4467cb13917
    resource: repo://descpy-app/lib/core/data/http_devices_repository.dart
  - id: openwiki-source-d4fc2119fc8037d8a1c148b2
    resource: repo://descpy-app/lib/core/data/sidecar_events.dart
  - id: openwiki-source-290ae0ba26349187c1a4ed0e
    resource: repo://descpy-app/lib/core/domain/devices_state.dart
  - id: openwiki-source-ca10bfdbc2f5b5c4e42e9501
    resource: repo://descpy-app/lib/core/presentation/bloc/devices_bloc.dart
generated: { by: "openwiki/0.11.0", at: "2026-12-28T18:33:44.769Z" }
---

# Live device tracking

Device state is push-driven rather than polled by the app. The sidecar follows adb, publishes complete device lists on an SSE endpoint, and the Flutter monitor owns the current list, selection, and recovery state.

```mermaid
sequenceDiagram
  participant Adb as adb server
  participant Feed as DeviceFeed
  participant Api as GET devices events
  participant Repo as HttpDevicesRepository
  participant Monitor as DeviceMonitor
  participant Bloc as DevicesBloc
  Adb->>Feed: tracked device list
  Feed->>Feed: settle and enrich list
  Feed->>Api: changed full list
  Api->>Repo: SSE data event or ping
  Repo->>Monitor: parsed device list
  Monitor->>Bloc: DevicesState
  Monitor->>Repo: reconnect after failure
```

This sequence shows the normal adb-to-SSE-to-monitor path. Each data event is a complete replacement list, not a delta.

## Sidecar: tracking and publishing

`AdbDevices.follow_devices` opens a `DeviceFeed`, whose underlying `DeviceTracker` follows adb's `host:track-devices-l` service. adb provides a complete list after each change. The feed waits for its **first** list before the HTTP response begins: an unavailable adb, an immediate end, malformed tracker output, or a first-list timeout can therefore become an HTTP error rather than a stream that fails after status `200`.

Once tracking has started, `DeviceFeed` has deliberately different failure semantics. It settles a changed list for 0.2 seconds and consumes immediately available later lists, using the newest one; the timer begins at the first change, so continuing changes do not postpone publication indefinitely. It enriches attached devices through `describe_devices`, retains details for devices that remain present, and yields only lists different from the previous emitted list. A `ToolError` after the initial list is logged, closes the feed, and ends the SSE response rather than changing an already-started HTTP status.

`GET /devices/events` opens that feed as a dependency and closes it when the HTTP client leaves. It serializes each yielded list using the same `DevicesResponse` representation as one-shot `GET /devices`. The response sends an SSE keepalive comment after 15 seconds with no event; the endpoint’s stream loop is also registered with `end_on_shutdown`, so shutdown closes the tracker and active client stream. `GET /devices` remains the one-shot alternative and includes attached devices even when they are not ready to mirror.

## Flutter: framing, validation, and silence detection

`HttpDevicesRepository.watchDevices` connects to `/devices/events` with `Accept: text/event-stream` and delegates generic framing to `watchSidecarEvents`.

- The parser decodes UTF-8 incrementally, accepts either line ending, collects the contents of one or more `data:` lines until a blank line, joins them with a newline, and JSON-decodes that event.
- SSE comments and fields other than `data:` are ignored for payload construction, but **any received response chunk** resets the silence timer. Thus sidecar ping comments keep a quiet but healthy connection alive.
- The default silence limit is 45 seconds—three times the sidecar's 15-second keepalive. Silence, connection/open failures, a broken response, or stream completion is surfaced as `SidecarUnreachableException`; a non-success HTTP response is parsed as a sidecar response error where possible.
- A valid device event must contain a `devices` list. Each row needs string `name`, `serial`, and recognized `state`; Android version and API level are optional and must be correctly typed when present. Duplicate serials are rejected, because rows are keyed by serial in the UI.

Focused repository tests exercise fragmented chunks and CRLF, a multi-byte UTF-8 character split across chunks, multi-line data events, ignored ping/other fields, malformed payloads and duplicate serials, HTTP errors, connection loss, cancellation, and the distinction between periodic comments and actual silence.

## Monitor and reconnection lifecycle

`DevicesBloc` follows devices only while `HealthMonitor` reports the sidecar healthy; a health transition starts `DeviceMonitor.follow` or stops it. A manual refresh is ignored while unhealthy. The monitor replaces its state with each complete list and starts a new subscription one second after any stream failure or completion.

Failure handling depends on whether the current connection delivered its first list:

| Failure point | Result |
|---|---|
| Before a list arrives | The monitor publishes an error and clears known devices for that connection, then retries. |
| After a list arrives, and the error is `SidecarUnreachableException` | The known list and current selection remain visible, marked `isReconnecting`, then the monitor retries. |
| After a list arrives, but the sidecar reported another error | The monitor publishes that error rather than retaining the list, then retries. |

The bloc treats the first error in a failure series as a reason to invoke a health check; non-sidecar exceptions are additionally reported through the bloc error channel. This prevents repeated retry errors from repeatedly initiating the same health-check transition.

## Target selection and downstream readiness

A user can select only a device that is currently ready. On every incoming full list, the monitor retains the selected serial only if that serial is still ready. If the selected device departs or becomes non-ready, selection is cleared permanently: if the same serial later returns, it is **not** silently selected again. This stale-state protection prevents a downstream action from running on a reattached device without a new user choice.

The target is consequently the explicitly selected ready device, or, when there is no selection, the only ready device; multiple ready devices require a choice. Downstream features should obtain the run target through the app’s readiness-aware target watcher rather than treating a cached serial as actionable. See [Flutter app architecture](../architecture/flutter-app.md) and [Launching sessions](launching-sessions.md).

## Operational boundaries and safe changes

- Keep stream startup failures separate from failures after the first tracked list. Moving the initial tracker read into the streaming loop would turn diagnosable `502`/`503` responses into opaque disconnected streams.
- Preserve full-list semantics when adding a device field or consumer: they allow a reconnecting client to converge without replaying event history.
- Treat device names and serials as private. The devices router rejects web-page requests before exposing either one.
- When adding a live endpoint, use the same lifecycle pattern: acquire/start the source before response start when status errors matter, close it on client departure, and register its long-running loop for shutdown.

Related: [Sidecar architecture](../architecture/sidecar.md), [Talking to adb's server](../integrations/adb-server.md), and [Phone audio](phone-audio.md).
