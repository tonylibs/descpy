---
type: workflow
title: App and sidecar lifecycle
description: How a Windows release starts, probes, restarts and ends its own sidecar, how development differs, and how health reaches the user.
tags: [lifecycle, sidecar, windows, health, supervision]
verified:
  - by: openwiki/0.11.0
    at: 2026-12-28T07:31:24.357Z
sources:
  - id: openwiki-source-6edf0b4d9d8b48518f36cf88
    resource: repo://descpy-app/lib/core/application/health_monitor.dart
  - id: openwiki-source-2a0fee49f0415892eaf47393
    resource: repo://descpy-app/lib/core/data/app_config.dart
  - id: openwiki-source-879af0ca2e79f51cb8fc0607
    resource: repo://descpy-app/lib/core/data/sidecar/sidecar_log.dart
  - id: openwiki-source-41ca4c3c9e9ea7b2919c3990
    resource: repo://descpy-app/lib/core/data/sidecar/sidecar_process.dart
  - id: openwiki-source-2de407c5c7578d4f80edf9d1
    resource: repo://descpy-app/lib/core/domain/health_state.dart
  - id: openwiki-source-41827852e589b8ad36fd1255
    resource: repo://descpy-app/lib/features/health/presentation/health_shell.dart
  - id: openwiki-source-5f6d3bb3a80ab85b28447b7a
    resource: repo://descpy-app/windows/runner/app_lifetime.cpp
  - id: openwiki-source-88ac978de3cc650b85688b65
    resource: repo://descpy-app/windows/runner/CMakeLists.txt
  - id: openwiki-source-a9fa2b65be04adc34fa93db9
    resource: repo://descpy-app/windows/runner/main.cpp
generated: { by: "claude-code", at: "2026-12-28T07:31:24.357Z" }
---

# App and sidecar lifecycle

## Who starts the sidecar

`AppConfig.load()` decides once, before the UI runs:

| Build | Sidecar | Address |
|---|---|---|
| Windows release without `DESCPY_API_URL` | `OwnSidecar` starts `sidecar\descpy-api.exe` | `127.0.0.1` and a free port |
| Everything else | `ExternalSidecar`: started by hand | `DESCPY_API_URL`, or `http://127.0.0.1:8000` |

`DESCPY_API_URL` is a `--dart-define` and fixed at build time. The free port is chosen once, so a restarted sidecar keeps its address.

An external sidecar always counts as running. Only a health check can tell whether it answers.

## Start of a release

1. The Windows runner lets only one app run per user session. A second start brings the first window to the front and exits.
2. The runner puts its own process into a kill-on-close job object.
3. `main` loads the configuration and picks a port.
4. The health bloc is created, which starts `SidecarProcess`.
5. The app probes until any answer arrives. Even an error answer counts, because judging health is a separate step.
6. `HealthMonitor` then requests `GET /health`, and the page appears.

## Supervision

```mermaid
stateDiagram-v2
  [*] --> Starting
  Starting --> Running: answers
  Starting --> Failed: files missing, exits, or 30 s pass
  Running --> Restarting: process exits
  Restarting --> Running: answers
  Restarting --> Failed: 3 restarts in a row
  Failed --> Starting: Retry
```

The numbers are in `SidecarLimits`. Each restart waits 1 second, and a sidecar that ran for a minute gets a full set of restarts again.

A first start that fails is not repeated by itself. The user has to press Retry, which also replaces a sidecar that runs but no longer answers.

Each start has a session object, so work that belongs to an older start notices that it is outdated and stops.

## Health and what the user sees

`HealthMonitor` checks when the sidecar starts running, and when a feature reports a failure. It keeps the last result until the new one arrives.

| Situation | Shown |
|---|---|
| Starting | Starting status |
| Restarting after a good check | Reconnecting status; the page keeps its content |
| Unhealthy answer | Banner with the reason and hint from the sidecar |
| Error or malformed answer | Banner with a general text |
| No answer, and no start in progress | A view that replaces the page |

Actions are disabled during a restart. The difference between `isHealthy` and `canMirror` is explained in [Flutter app architecture](../architecture/flutter-app.md).

## Ending

Closing the app, killing it or a crash ends the sidecar, scrcpy windows and an adb server that descpy started. Windows does this through the job object, so no cleanup code has to run (ADR-0012). Processes are ended hard.

If only the sidecar crashes, mirror windows stay open. The hidden process that plays the phone's sound ends with the sidecar instead. See [Running scrcpy processes](../integrations/scrcpy-processes.md).

If the job object cannot be created, the app still runs, without the guarantee.

## Finding problems

The app writes the sidecar's output and its own notes to `%LOCALAPPDATA%\descpy\logs\sidecar.log`, or to `logs` in `DESCPY_DATA_DIR`. The log of the previous run is `sidecar.previous.log`. Logs can contain device serials. Failing to write the log never causes an error in the app.

The release smoke test reads the texts `started as process` and `ready on port` from this log. See [Windows release pipeline](../operations/release.md) before changing them.

## Tests

`test/core/` tests `SidecarProcess` with a compiled fake sidecar. Bloc and widget tests use `FakeSidecar`, which starts no process. The packaging script checks start and end with the real programs.
