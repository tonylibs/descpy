---
type: workflow
title: Live device tracking
description: How a plugged-in phone reaches the app, from adb's server through the sidecar's event stream to the device that features run on, including failures and reconnects.
tags: [devices, adb, sse, streaming, workflow]
verified:
  - by: openwiki/0.11.0
    at: 2026-12-28T07:31:24.357Z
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
  - id: openwiki-source-290ae0ba26349187c1a4ed0e
    resource: repo://descpy-app/lib/core/domain/devices_state.dart
  - id: openwiki-source-ca10bfdbc2f5b5c4e42e9501
    resource: repo://descpy-app/lib/core/presentation/bloc/devices_bloc.dart
generated: { by: "claude-code", at: "2026-12-28T07:31:24.357Z" }
---

# Live device tracking

The app never polls for devices. A change travels as a push from adb's server to the page.

```mermaid
sequenceDiagram
  participant ADB as adb server
  participant F as DeviceFeed
  participant R as GET /devices/events
  participant M as DeviceMonitor
  participant B as Feature blocs
  ADB->>F: whole device list after a change
  F->>F: wait 0.2 s, add names and versions
  F->>R: list, if it differs from the last
  R->>M: server-sent event
  M->>B: new DevicesState
```

## In the sidecar

`DeviceTracker` follows adb's `host:track-devices-l` service, which sends the whole list after every change. `DeviceFeed` turns that into useful updates:

- **It settles.** After a change it waits 0.2 seconds and uses the newest list, because a connecting phone is briefly reported as offline. The wait starts with the first change, so constant changes cannot hold updates back.
- **It adds details.** Names and Android versions of ready devices are read once and remembered while the device stays ready. A detail that could not be read is tried again with the next change.
- **It skips repeats.** Only a list that differs from the last one is sent.

`GET /devices` returns the same data once, for clients that do not want a stream.

### The stream

Each event holds the full list, so a client needs no history. A comment is sent after 15 quiet seconds.

The feed is opened in a dependency, before the response starts. A missing adb therefore gives a normal `503` or `502` instead of a broken stream. After the first list, a failure ends the stream and is only logged.

The endpoint wraps its loop in `end_on_shutdown`, as every endless stream must. See [Sidecar layers and HTTP API](../architecture/sidecar.md).

## In the app

`HttpDevicesRepository` reads the stream line by line. It fails if nothing arrives for 45 seconds, three times the keepalive, and rejects a list that names a serial twice.

`DevicesBloc` starts following when descpy becomes healthy, and stops when it is not. `DeviceMonitor` holds the state and connects again 1 second after a stream ends:

| What happened | State |
|---|---|
| Connection lost, a list is known | The list stays, marked as reconnecting |
| The sidecar reported an error, or no list is known | An error; the list is gone |

The first failure of a series also asks for a health check, as the service may have stopped.

## Which device is used

The target is the device that the user selected, or else the only ready one. With several ready devices and no selection, the user has to choose.

A selection is dropped for good once its device is not ready any more. If the phone comes back, it is not selected again, so an action cannot run on it by surprise.

Features read the target through `watchRunTarget`, which joins it with health. See [Flutter app architecture](../architecture/flutter-app.md).

## Extending

- **A new device detail:** add it to `DeviceDetails` and `Device`, the response schema, and the Dart parser. Treat it as optional, since a phone may not answer.
- **Another live value:** push it as events with the full state each time, open its source in a dependency, and wrap the loop in `end_on_shutdown`.

## Tests

Sidecar: `test_adb_tracker.py`, `test_devices.py` and `test_shutdown.py`. App: `device_monitor_test.dart`, `devices_bloc_test.dart` and `http_devices_repository_test.dart`, which reads raw bytes from a fake event server.

Related: [Talking to adb's server](../integrations/adb-server.md).
