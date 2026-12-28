---
type: architecture
title: System overview and ownership
description: Process boundaries, resource ownership, trust boundaries, and the release runtime topology of descpy.
tags: [architecture, ownership, security, scrcpy, sidecar]
verified:
  - by: openwiki/0.11.0
    at: 2026-12-28T18:08:56.856Z
sources:
  - id: openwiki-source-136fc3b098262a4a544ee19a
    resource: repo://descpy-api/compose.yaml
  - id: openwiki-source-487d249d867010b0a0d86d56
    resource: repo://descpy-api/Dockerfile
  - id: openwiki-source-ecb32b31c2f0b9ad1c9e5623
    resource: repo://descpy-api/README.md
  - id: openwiki-source-ba61f49b8c925e78f5d9e9e6
    resource: repo://descpy-api/src/descpy_api/api/routers/sessions.py
  - id: openwiki-source-bceb4acb48e22d2c7ac148e1
    resource: repo://descpy-api/src/descpy_api/api/web_pages.py
  - id: openwiki-source-bfadccd60d0a628d902faa78
    resource: repo://descpy-api/src/descpy_api/domain/templates/entities.py
  - id: openwiki-source-aefc0f71aebfecada1515010
    resource: repo://descpy-api/src/descpy_api/entrypoint.py
  - id: openwiki-source-08190e1f6f6f70a98e92e857
    resource: repo://descpy-api/src/descpy_api/infrastructure/repositories/templates/models.py
  - id: openwiki-source-294d5ebc0d6f57de6f2d2856
    resource: repo://descpy-api/src/descpy_api/infrastructure/repositories/templates/repository.py
  - id: openwiki-source-2a0fee49f0415892eaf47393
    resource: repo://descpy-app/lib/core/data/app_config.dart
  - id: openwiki-source-41ca4c3c9e9ea7b2919c3990
    resource: repo://descpy-app/lib/core/data/sidecar/sidecar_process.dart
  - id: openwiki-source-5f6d3bb3a80ab85b28447b7a
    resource: repo://descpy-app/windows/runner/app_lifetime.cpp
  - id: openwiki-source-a9fa2b65be04adc34fa93db9
    resource: repo://descpy-app/windows/runner/main.cpp
  - id: openwiki-source-029927929adc82e8071a832a
    resource: repo://docs/adr/0001-scrcpy-cli-launcher-with-flutter-and-python-sidecar.md
  - id: openwiki-source-a4cc37e576cd151168b09bb6
    resource: repo://docs/adr/0003-scrcpy-exit-hang-on-windows.md
generated: { by: "openwiki/0.11.0", at: "2026-12-28T18:08:56.856Z" }
---

# System overview and ownership

descpy is a desktop GUI and local API for the `scrcpy` Android mirroring tool. It launches the version-pinned `scrcpy` command-line program rather than implementing its wire protocol, so a mirror appears in scrcpy's native window rather than in the Flutter UI. The Python API is also available to scripts and AI agents. See [ADR-0001](../../docs/adr/0001-scrcpy-cli-launcher-with-flutter-and-python-sidecar.md) and [the project README](../../README.md).

## Process topology

```mermaid
flowchart LR
  App["Flutter desktop app"] -->|"local HTTP"| API["FastAPI sidecar"]
  Clients["Scripts and AI agents"] -->|"HTTP"| API
  App -->|"starts and supervises in releases"| API
  API -->|"launches"| Scrcpy["scrcpy native windows"]
  API -->|"uses"| Adb["adb"]
  Scrcpy -->|"uses"| Adb
  Adb -->|"connects"| Device["Android device"]
  API -->|"persists app data"| Data["sidecar app data"]
```

This shows the runtime control and resource boundaries: the Flutter application is an API client and the sidecar is the only component that operates `scrcpy`, `adb`, and persisted application data.

- **Flutter desktop app (`descpy-app`)** owns presentation and UI-local operating-system actions. Its root view opens and closes feature blocs as the chosen mode and sidecar health change; it does not host the mirrored video. See [Flutter app architecture](flutter-app.md).
- **FastAPI sidecar (`descpy-api`)** exposes the local API and includes routers for health, devices, apps, `scrcpy`, Mirror, Dex, Camera, templates, sessions, and events. It is the execution boundary for external tools. See [Sidecar layers and HTTP API](sidecar.md).
- **`scrcpy` and `adb`** are programs invoked by the sidecar. A release bundles the required tools; development can resolve them from `PATH`.
- **Android device** communication is through `adb` and the launched `scrcpy` process. The optional icon-provider Android helper is not installed automatically and is not required to list or launch apps.

## Ownership rule

The architecture assigns each resource to one process boundary:

| Resource | Owner |
|---|---|
| `scrcpy` sessions, `adb` operations, and app data | Sidecar |
| Sidecar startup and supervision | Flutter application |
| UI-local helpers, such as opening a folder | Flutter application |

The Flutter application must not start `scrcpy` or `adb` sessions. Keeping process control in the sidecar gives API clients one control plane and prevents duplicate command construction or conflicting launches for a device. The rationale and intended resource split are recorded in [ADR-0001](../../docs/adr/0001-scrcpy-cli-launcher-with-flutter-and-python-sidecar.md).

## Lifetime and release boundary

The Windows runner places itself in a Windows Job Object configured with `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`. The job handle intentionally remains open, so Windows terminates processes in the job when the application process ends. The runner also uses a per-user-session named mutex to enforce one app instance and brings the existing window forward when possible.

A Windows release is a portable directory containing the Flutter executable, its data, the sidecar, and tools. In a Windows release without `DESCPY_API_URL`, the app chooses a free `127.0.0.1` port once, starts `sidecar\descpy-api.exe`, and keeps that address when restarting it. It waits up to 30 seconds for an answer, then restarts an unexpectedly stopped sidecar up to three times with a one-second delay; a sidecar that has stayed up for a minute resets that restart count. Development and builds configured with `DESCPY_API_URL` use an externally started sidecar instead. See [App and sidecar lifecycle](../workflows/app-and-sidecar-lifecycle.md) and [Quickstart](../quickstart.md).

The Docker image is a separate API deployment mode: it bundles static scrcpy 5.0, listens on `0.0.0.0` inside the container, and Compose publishes port 8000 only on host loopback. It lacks the display and device `adb` access required for mirroring, so its documented useful check is `/scrcpy/version`.

## Trust boundaries

The sidecar accepts API requests but also starts local processes, making the local HTTP boundary security-sensitive.

- The sidecar binds to `127.0.0.1` by default. The release launcher passes its chosen loopback host and port explicitly.
- The intended client contract is typed API input, not raw `scrcpy` arguments or shell commands.
- The local API is deliberately reusable by scripts and AI agents as well as the Flutter app.
- A release keeps tools beside the app rather than requiring a system-wide Python or separate `scrcpy`/`adb` installation.

The template router applies a browser-request guard. It accepts only `127.0.0.1` or `localhost` hosts and rejects a request with a mismatched `Origin`, covering browser cross-site requests and DNS rebinding. This is not authentication: local programs are still able to call the API, and ADR-0001 identifies a per-launch token as the intended additional protection.

## Sessions and templates: current status

**Sessions are not tracked yet.** The main FastAPI app registers a sessions router, but that router has no endpoints. A successful asynchronous launch response should therefore not be read as proof that a mirror remains active; likewise, a `scrcpy` process that has not exited alone is not proof of a working mirror. See [Launching sessions](../workflows/launching-sessions.md).

**App templates are implemented and persisted by the sidecar.** `Default` is a built-in template with ID `0`, has no database row, and cannot be changed or deleted. User templates are stored in the sidecar’s SQLite `app_templates` table. A separate single-row selection table persists the selected template; its nullable foreign key resets the selection to `Default` if the selected user template is deleted. Template endpoints are protected from browser-page requests. See [Storage](../concepts/storage.md).

## Decision records and specifications

- [Architecture decisions](../../docs/adr/) record durable technical choices.
- [Current behavior specifications](../../openspec/specs/) describe accepted behavior.
- [Changes in progress](../../openspec/changes/) track work before it is archived.
