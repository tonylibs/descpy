---
type: guide
title: descpy quickstart
description: Orient coding agents to descpy’s Flutter desktop client and FastAPI sidecar, local commands, ownership boundaries, and task-specific documentation.
tags: [quickstart, onboarding, architecture, development]
verified:
  - by: openwiki/0.11.0
    at: 2026-12-28T18:33:44.769Z
sources:
  - id: openwiki-source-8037e2358a2c4f9b2c722a11
    resource: repo://AGENTS.md
  - id: openwiki-source-1ee342b1b298559774691bda
    resource: repo://descpy-api/ARCHITECTURE.md
  - id: openwiki-source-ecb32b31c2f0b9ad1c9e5623
    resource: repo://descpy-api/README.md
  - id: openwiki-source-ba61f49b8c925e78f5d9e9e6
    resource: repo://descpy-api/src/descpy_api/api/routers/sessions.py
  - id: openwiki-source-2319b5cdb197fef1df8b0063
    resource: repo://descpy-api/src/descpy_api/infrastructure/scrcpy/phone_sound.py
  - id: openwiki-source-2a0fee49f0415892eaf47393
    resource: repo://descpy-app/lib/core/data/app_config.dart
  - id: openwiki-source-23775c3de52f3ab95a13cb8b
    resource: repo://README.md
generated: { by: "openwiki/0.11.0", at: "2026-12-28T18:33:44.769Z" }
---

# descpy quickstart

descpy is a Flutter desktop client and local FastAPI sidecar for the real `scrcpy` command-line tool. The sidecar is also the local API for scripts and coding agents; mirrors and app windows are native scrcpy windows, not Flutter-rendered video. Start with [System overview and ownership](architecture/system-overview.md) for the architectural model.

## Ownership before implementation

The sidecar is the only owner of `scrcpy` sessions, `adb` operations, and persisted application data. Flutter owns presentation and UI-local helpers. In a qualifying bundled Windows release, it also starts and supervises its sidecar; it never starts `scrcpy` or `adb` itself. Keep tool execution and storage behind the typed sidecar API. [Sidecar layers and HTTP API](architecture/sidecar.md) and [Flutter app architecture](architecture/flutter-app.md) explain the two sides of that boundary.

Development deliberately has a different process owner: start the sidecar externally, then run the Flutter app against it. Only a Windows release build without `DESCPY_API_URL` starts the bundled `sidecar\descpy-api.exe`; debug and profile builds do not. This distinction lets development, scripts, and agents use the same API without creating a second owner.

Session tracking is not implemented. A launch acceptance is not a session record or proof that a window remains usable; use the relevant workflow rather than designing against a session-state API.

## Local setup

Install [uv](https://docs.astral.sh/uv/), Flutter, and development copies of `scrcpy` and `adb` on `PATH`. Alternatively, `DESCPY_TOOLS_MANIFEST` may point to a `tools.json` containing both tools. A configured manifest is authoritative: its relative paths resolve from the manifest directory and it does not fall back to `PATH`.

Start the sidecar from `descpy-api/`:

```sh
uv sync
uv run fastapi dev src/descpy_api/main.py
```

Then start the desktop client from `descpy-app/`:

```sh
flutter run -d windows
```

The development client normally uses `http://127.0.0.1:8000`; pass `--dart-define=DESCPY_API_URL=...` for another sidecar address. Check readiness without a device through `GET /health`, and diagnose tool discovery through `GET /scrcpy/version`. See [the sidecar README](../descpy-api/README.md) and [the Flutter app README](../descpy-app/README.md) for configuration and user-facing behavior.

## Safe change baseline

- Keep requests typed; do not expose raw scrcpy arguments or move command construction to Flutter.
- Respect the sidecar’s inward layers and the Flutter feature layers. Update the hand-written Python schemas and Dart client together when an API changes.
- Start external processes through `ProcessRunner`; use `ScrcpyAdapter` for device-connected scrcpy starts.
- For data changes, use a new hand-written migration rather than changing a released migration.

[AGENTS.md](../AGENTS.md) is the complete coding-agent guide. Use [descpy-api architecture](../descpy-api/ARCHITECTURE.md) or [descpy-app architecture](../descpy-app/ARCHITECTURE.md) once the task map identifies the owning side.

## Check before handing off

Run the narrow checks for the changed area first:

```sh
# descpy-api/
uv run pytest
uv run ruff check src tests
uv run ruff format --check src tests

# descpy-app/
dart format --output=none --set-exit-if-changed lib test
flutter analyze
flutter test
```

Integration-marked sidecar tests need real `scrcpy` and `adb` on `PATH`; ordinary tests use fakes. [Testing and CI](operations/testing.md) maps focused fixtures, architecture tests, CI coverage, and the required real-device check for user-facing work.

## Route by task

| Task | Start here | Then consult |
|---|---|---|
| Understand ownership, local API boundary, deployment mode, or the absence of session tracking | [System overview and ownership](architecture/system-overview.md) | [Sidecar layers and HTTP API](architecture/sidecar.md) |
| Add or change an endpoint, use case, error mapping, SSE stream, external-tool adapter, or persisted sidecar behavior | [Sidecar layers and HTTP API](architecture/sidecar.md) | [SQLite storage and migrations](concepts/storage.md) for data changes; [scrcpy processes](integrations/scrcpy-processes.md) for launches |
| Change a widget, Bloc, dependency construction, monitor, or client-side failure behavior | [Flutter app architecture](architecture/flutter-app.md) | The relevant workflow below |
| Change Mirror, Dex, Camera, apps, templates, or their typed launch settings | [Launching Mirror, Dex, Camera and apps](workflows/launching-sessions.md) | [Scrcpy options and the grouped Profiler](concepts/scrcpy-profiler.md) |
| Add or change the Audio mode, audio status stream, media controls, privacy behavior, or shared sound lifecycle | [Playing and following phone audio](workflows/phone-audio.md) | [Flutter app architecture](architecture/flutter-app.md) and [Sidecar layers and HTTP API](architecture/sidecar.md) |
| Change device discovery, reconnect behavior, or target selection | [Live device tracking](workflows/device-tracking.md) | [adb-server integration](integrations/adb-server.md) |
| Change persisted settings, templates, database schema, or upgrade behavior | [SQLite storage and migrations](concepts/storage.md) | [Sidecar layers and HTTP API](architecture/sidecar.md) |
| Add tests, investigate CI, package a build, or modify the release workflow | [Testing and CI](operations/testing.md) | [Windows release pipeline](operations/release.md) |

For Audio, do not model sound as a Flutter-owned player or as an independent window. The sidecar’s `PhoneSound` shares one hidden player per phone with sound-enabled Mirror, Dex, and app windows; [the dedicated Audio workflow](workflows/phone-audio.md) is the source of lifecycle and privacy rules.

For launch behavior, a successful asynchronous response is not proof of a usable window. [Launching Mirror, Dex, Camera and apps](workflows/launching-sessions.md) distinguishes each response boundary and the template-selection flow. For release-only sidecar ownership, packaging, and smoke tests, use [Windows release pipeline](operations/release.md) rather than extrapolating from the external development setup.
