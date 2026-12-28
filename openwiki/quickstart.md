---
type: guide
title: descpy quickstart
description: What descpy is, how to run it for development, the rules that matter most, and which wiki page to read for a given task.
tags: [quickstart, overview, onboarding, routing]
verified:
  - by: openwiki/0.11.0
    at: 2026-12-28T07:31:24.357Z
sources:
  - id: openwiki-source-ecb32b31c2f0b9ad1c9e5623
    resource: repo://descpy-api/README.md
  - id: openwiki-source-ba61f49b8c925e78f5d9e9e6
    resource: repo://descpy-api/src/descpy_api/api/routers/sessions.py
  - id: openwiki-source-2a0fee49f0415892eaf47393
    resource: repo://descpy-app/lib/core/data/app_config.dart
  - id: openwiki-source-23775c3de52f3ab95a13cb8b
    resource: repo://README.md
generated: { by: "claude-code", at: "2026-12-28T07:31:24.357Z" }
---

# descpy quickstart

descpy is a desktop GUI for [scrcpy](https://github.com/Genymobile/scrcpy), which mirrors and controls Android phones. It launches the real scrcpy program, so pictures appear in scrcpy's own windows. It is in early development: Mirror, Dex, Camera and Apps work, but running sessions are not tracked yet.

## Parts of the repository

| Folder | Content |
|---|---|
| `descpy-api/` | Python FastAPI sidecar. Runs scrcpy and adb, and stores data |
| `descpy-app/` | Flutter desktop app, a client of the sidecar |
| `descpy-icon-provider/` | Optional Android helper for launcher icons |
| `.github/` | CI, and the Windows release with its scripts |
| `docs/adr/` | Architecture decisions |
| `openspec/` | Specs of current behavior, and changes in progress |

## Run it

You need [uv](https://docs.astral.sh/uv/), Flutter, and `scrcpy` and `adb` on your `PATH`.

```sh
cd descpy-api
uv sync
uv run fastapi dev src/descpy_api/main.py    # http://127.0.0.1:8000, docs at /docs
```

In a second terminal:

```sh
cd descpy-app
flutter run -d windows
```

In development you start the sidecar yourself. Only a Windows release starts its own.

`curl http://127.0.0.1:8000/health` tells whether the sidecar is ready; no phone is needed. To use the app, connect a phone with USB debugging on.

## Rules that matter most

1. **Only the sidecar runs scrcpy and adb.** The app never does.
2. **Clients send typed settings, never scrcpy arguments**, as some options write files.
3. **Start every scrcpy that connects to a phone through `ScrcpyAdapter`**, and every process through `ProcessRunner`.
4. **Layers point inward** in both projects, and a test enforces it.
5. **Change the Dart and Python API models together.** No test compares them.
6. **Never change a released database migration.**

`AGENTS.md` has the full list of conventions, and each project has an `ARCHITECTURE.md`.

## Where to read next

| Task | Page |
|---|---|
| Understand the whole system | [System overview and ownership](architecture/system-overview.md) |
| Add or change an endpoint | [Sidecar layers and HTTP API](architecture/sidecar.md) |
| Change the UI or a bloc | [Flutter app architecture](architecture/flutter-app.md) |
| Add a setting or a scrcpy option | [Scrcpy options and the Profiler](concepts/scrcpy-profiler.md) |
| Store something new | [SQLite storage and migrations](concepts/storage.md) |
| Change what a launch does, or work on Apps and icons | [Launching sessions](workflows/launching-sessions.md) |
| Debug a device that is missing or outdated | [Live device tracking](workflows/device-tracking.md) |
| Debug a sidecar that does not start or stop | [App and sidecar lifecycle](workflows/app-and-sidecar-lifecycle.md) |
| Debug scrcpy starts or sound | [Running scrcpy processes](integrations/scrcpy-processes.md) |
| Ask a phone something through adb | [Talking to adb's server](integrations/adb-server.md) |
| Write tests, or fix CI | [Testing and CI](operations/testing.md) |
| Publish a release, or upgrade scrcpy | [Windows release pipeline](operations/release.md) |
