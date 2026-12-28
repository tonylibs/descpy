---
type: guide
title: descpy quickstart
description: Orient coding agents to descpy’s Flutter desktop client and FastAPI sidecar, local commands, ownership boundaries, and task-specific documentation.
tags: [quickstart, onboarding, architecture, development]
verified:
  - by: openwiki/0.11.0
    at: 2026-12-28T18:08:56.856Z
sources:
  - id: openwiki-source-8037e2358a2c4f9b2c722a11
    resource: repo://AGENTS.md
  - id: openwiki-source-1ee342b1b298559774691bda
    resource: repo://descpy-api/ARCHITECTURE.md
  - id: openwiki-source-ecb32b31c2f0b9ad1c9e5623
    resource: repo://descpy-api/README.md
  - id: openwiki-source-ba61f49b8c925e78f5d9e9e6
    resource: repo://descpy-api/src/descpy_api/api/routers/sessions.py
  - id: openwiki-source-2a0fee49f0415892eaf47393
    resource: repo://descpy-app/lib/core/data/app_config.dart
  - id: openwiki-source-c8e42f29d6c8f0c73547f4a4
    resource: repo://descpy-app/lib/features/apps/data/http_templates_repository.dart
  - id: openwiki-source-5d736bef501a800b47ee496e
    resource: repo://descpy-app/lib/features/apps/presentation/app_grid.dart
  - id: openwiki-source-fd999b3f6b7d67fe819dfdd4
    resource: repo://descpy-app/lib/features/apps/presentation/bloc/apps_bloc.dart
  - id: openwiki-source-23775c3de52f3ab95a13cb8b
    resource: repo://README.md
generated: { by: "openwiki/0.11.0", at: "2026-12-28T18:08:56.856Z" }
---

# descpy quickstart

descpy is a desktop GUI and local API for [scrcpy](https://github.com/Genymobile/scrcpy). The Flutter app is one client of a local Python FastAPI sidecar; scripts and AI agents can use that API too. The sidecar launches the pinned `scrcpy` CLI, so mirrors and app windows are native scrcpy windows rather than Flutter-rendered video. The project is an early desktop proof of concept, currently exercised on Windows.

## Mental model

```mermaid
flowchart LR
  App["Flutter desktop app"] -->|"local HTTP"| API["FastAPI sidecar"]
  Clients["Scripts and AI agents"] -->|"local HTTP"| API
  App -->|"starts/supervises in qualifying release builds"| API
  API -->|"launches / operates"| Tools["scrcpy and adb"]
  API -->|"owns"| Data["SQLite app data"]
  Tools --> Device["Android device"]
```

The sidecar is the resource owner: it runs `scrcpy` and `adb` and owns persisted app data. Flutter owns presentation, UI-local OS actions, and—in a Windows release that it owns—the sidecar process. Do not move tool execution or app-data access into the client. [System overview and ownership](architecture/system-overview.md) explains the boundary and release topology.

Running sessions are **not tracked yet**. A successful launch is not proof that a window stayed usable; do not design a feature around session-state APIs that do not exist.

## Run locally

Install [uv](https://docs.astral.sh/uv/), Flutter, and development copies of `scrcpy` and `adb` on `PATH`. A `DESCPY_TOOLS_MANIFEST` may instead identify both bundled tools; when it is set, it is authoritative and there is no `PATH` fallback.

Start the sidecar from `descpy-api/`:

```sh
uv sync
uv run fastapi dev src/descpy_api/main.py
```

Then start the desktop client from `descpy-app/`:

```sh
flutter run -d windows
```

Development deliberately uses an externally started sidecar, normally at `http://127.0.0.1:8000`. A Windows release starts its bundled sidecar only when it has no `DESCPY_API_URL`; debug and profile builds do not. To check readiness without a device, call `GET /health`; use `GET /scrcpy/version` to diagnose tool resolution. See [the sidecar README](../descpy-api/README.md) and [the Flutter app README](../descpy-app/README.md) for the operational details.

## Non-negotiable change rules

1. **Keep one owner.** Only the sidecar may start `scrcpy` or `adb` sessions and access the SQLite data; Flutter must not duplicate those operations.
2. **Keep the API typed.** Never accept or send raw scrcpy argument strings. Add typed feature or template inputs and compile them inside the sidecar.
3. **Use the process boundaries.** Start processes through `ProcessRunner`; start device-connected scrcpy through `ScrcpyAdapter`, which serializes starts for a device.
4. **Respect inward layers.** Sidecar code is `domain → application → infrastructure/api`; Flutter features use their domain, application, data, and presentation layers. Architecture tests enforce the import rules.
5. **Change both hand-written API sides.** Update Python schemas and the Dart client together; they are not generated from one another or automatically compared.
6. **Treat migrations as immutable releases.** Add a new hand-written migration; never edit one that has shipped.

Use [AGENTS.md](../AGENTS.md) for the complete conventions and commands, [descpy-api architecture](../descpy-api/ARCHITECTURE.md) when changing sidecar code, and [descpy-app architecture](../descpy-app/ARCHITECTURE.md) when changing client code.

## Checks before a change

Run the narrow checks for the area first, then the repository checks required by CI when the change crosses boundaries:

```sh
# descpy-api/
uv run pytest
uv run ruff check src tests
uv run ruff format src tests

# descpy-app/
flutter analyze
flutter test
dart format lib test
```

Integration-marked sidecar tests require real `scrcpy` and `adb` on `PATH`. The [testing guide](operations/testing.md) maps focused tests and CI expectations; [release](operations/release.md) covers frozen Windows packaging and release-only behavior.

## Route by task

| If you need to… | Read this first | Then |
|---|---|---|
| Understand process ownership, release topology, trust boundaries, or the current status of sessions/templates | [System overview and ownership](architecture/system-overview.md) | [Sidecar layers and HTTP API](architecture/sidecar.md) |
| Add an endpoint, use case, error mapping, or external-tool adapter | [Sidecar layers and HTTP API](architecture/sidecar.md) | [SQLite storage and migrations](concepts/storage.md) when it persists data |
| Change a widget, bloc, dependency injection, or client-side error handling | [Flutter app architecture](architecture/flutter-app.md) | [Launching Mirror, Dex, Camera and apps](workflows/launching-sessions.md) for a launch flow |
| Add a Mirror, Dex, Camera, or app-launch setting | [Scrcpy options and the grouped Profiler](concepts/scrcpy-profiler.md) | [Launching Mirror, Dex, Camera and apps](workflows/launching-sessions.md) |
| Change stored data or an upgrade path | [SQLite storage and migrations](concepts/storage.md) | [Sidecar layers and HTTP API](architecture/sidecar.md) |
| Change app-template persistence or the remembered default selection | [SQLite storage and migrations](concepts/storage.md) | [Flutter app architecture](architecture/flutter-app.md) |
| Change template creation, editing, deletion, or selection UI | [Flutter app architecture](architecture/flutter-app.md) | [Launching Mirror, Dex, Camera and apps](workflows/launching-sessions.md) |
| Change what a normal app-tile click launches | [Launching Mirror, Dex, Camera and apps](workflows/launching-sessions.md) | [Scrcpy options and the grouped Profiler](concepts/scrcpy-profiler.md) |
| Change the one-off **Open with…** choice for a single app launch | [Launching Mirror, Dex, Camera and apps](workflows/launching-sessions.md) | [Flutter app architecture](architecture/flutter-app.md) |
| Run or extend tests, CI, packaging, or a release | [Testing and CI](operations/testing.md) | [Windows release pipeline](operations/release.md) |

### Apps/templates: do not conflate these flows

Templates are named, sidecar-persisted app-launch choices; the selected template is a remembered preference. The Apps screen has separate paths to create or edit templates, to save a selected template for subsequent ordinary tile clicks, and to open one tile with a template chosen from **Open with…**. That one-off choice is passed with that launch—it does not change the remembered selection. The built-in Default is launched without a template ID, so it remains usable even when templates cannot be loaded.

Follow the task map rather than broadening a local UI change into a new generic scrcpy-option API. The [launching workflow](workflows/launching-sessions.md) traces the end-to-end behavior, while the [Profiler concept](concepts/scrcpy-profiler.md) documents the safe translation from choices to validated scrcpy options.
