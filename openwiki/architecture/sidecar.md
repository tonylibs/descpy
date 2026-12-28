---
type: architecture
title: Sidecar layers and HTTP API
description: How descpy-api is layered, composed and exposed over HTTP, how errors map to statuses, how it shuts down, and how to add an action.
tags: [python, fastapi, sidecar, api, architecture]
verified:
  - by: openwiki/0.11.0
    at: 2026-12-28T07:31:24.357Z
sources:
  - id: openwiki-source-4ffddcc97ea5da7fa1c1032c
    resource: repo://descpy-api/src/descpy_api/api/deps.py
  - id: openwiki-source-50d8bbea8d88b1e9f333707c
    resource: repo://descpy-api/src/descpy_api/api/errors.py
  - id: openwiki-source-4a3d45690a21402fbfefea2a
    resource: repo://descpy-api/src/descpy_api/api/lifespan.py
  - id: openwiki-source-e869e72a1310a056d3098507
    resource: repo://descpy-api/src/descpy_api/api/routers/health.py
  - id: openwiki-source-9ec31ecb2b00751b33f04a2b
    resource: repo://descpy-api/src/descpy_api/api/routers/scrcpy.py
  - id: openwiki-source-9c95fc3c38e881c96bc49d73
    resource: repo://descpy-api/src/descpy_api/api/shutdown.py
  - id: openwiki-source-bceb4acb48e22d2c7ac148e1
    resource: repo://descpy-api/src/descpy_api/api/web_pages.py
  - id: openwiki-source-aefc0f71aebfecada1515010
    resource: repo://descpy-api/src/descpy_api/entrypoint.py
  - id: openwiki-source-376567c54e7e186690f9c3d0
    resource: repo://descpy-api/tests/test_architecture.py
  - id: openwiki-source-baeff69d64ec9050169bf82a
    resource: repo://descpy-api/tests/test_composition.py
generated: { by: "claude-code", at: "2026-12-28T07:31:24.357Z" }
---

# Sidecar layers and HTTP API

`descpy-api` is a FastAPI service that owns all scrcpy, adb and app-data work. It serves the Flutter app, scripts and agents alike. The hand-written guide is `descpy-api/ARCHITECTURE.md`; the reasons are in ADR-0006.

## Layers

Imports point inward only, and `tests/test_architecture.py` checks every file.

| Layer | Holds | May import |
|---|---|---|
| `domain/` | Entities, errors, ports (`Protocol`s) | Standard library, Pydantic |
| `application/` | One class per action, with `execute()` | `domain`, standard library |
| `infrastructure/` | Adapters for tools, files and storage | `domain`, any library |
| `api/` | Routers, schemas, error mapping, providers | Every layer, but no storage library |

The two inner layers may not import standard library modules that start processes or open databases. `tools/` only keeps import paths documented for outside callers; the sidecar itself may not use it.

## Composition

`main.py` creates the app and adds the routers. `api/deps.py` builds use cases and adapters per request with ordinary constructors, so a test can override settings. Importing or composing the app starts no process and touches no storage, which `tests/test_composition.py` verifies with audit events.

Some objects must be shared by the whole process, and `api/deps.py` keeps one of each:

- `StartQueue`: scrcpy starts on one device must wait for each other
- `PhoneSound`: each phone is heard once
- `AdbServer`, one per tools manifest: adb's server is started once
- `InMemoryKnownApps`: the last app list of each device
- `SqliteBase`, one per data folder: the database is upgraded once

Creating a second one in a new code path would break the guarantee it exists for.

## Configuration

`Settings` reads the `DESCPY_` environment prefix:

- `DESCPY_TOOLS_MANIFEST`: path of a `tools.json` that names the scrcpy and adb binaries
- `DESCPY_DATA_DIR`: folder of the database; an empty value means the default folder

A frozen build without a manifest setting looks for `../tools/tools.json` next to its own folder.

## Endpoints

| Endpoint | Purpose |
|---|---|
| `GET /health` | Readiness. Unhealthy is also a `200`, with a reason and hint for users |
| `GET /scrcpy/version` | Version and path of scrcpy |
| `GET /devices`, `GET /devices/events` | Attached devices, once or as an event stream |
| `GET /devices/{serial}/displays` | Active displays |
| `GET /devices/{serial}/apps` | Apps that can be opened; up to 30 seconds |
| `POST /devices/{serial}/apps/icons` | Launcher icons of up to 12 listed apps |
| `POST /apps/run` | Open an app in its own window |
| `GET /mirror/settings`, `POST /mirror/run` | Mirror; `/dex` and `/camera` have the same pair |

Routers for sessions, events and templates exist but are empty.

Run endpoints answer `202`, which means started, not visible. See [Launching sessions](../workflows/launching-sessions.md).

### Input rules

Clients never send raw scrcpy arguments, because options such as `--record=<path>` write files. Run requests are typed models with `extra="forbid"` that compile through the [Profiler](../concepts/scrcpy-profiler.md).

`reject_web_pages` protects the device, app, Mirror, Dex and Camera routers. It refuses a non-local `Host` and a foreign `Origin` with `403`. It does not stop other local programs: the per-launch token planned in ADR-0001 is not built. `GET /health` and `GET /scrcpy/version` do not use the check.

## Errors

Infrastructure raises domain errors and knows nothing about HTTP. `api/errors.py` maps them:

| Error | Status |
|---|---|
| `ToolUnavailableError` | 503 |
| `ToolExecutionError` | 502 |
| `AppNotFoundError` | 404 |
| `UnsupportedDeviceError` | 409 |
| `StorageError` | 503 with a fixed text |

A new error type needs an entry in `_STATUS_BY_ERROR`. A `detail` must never contain tool output, since that can hold a serial.

## Shutdown

uvicorn waits for open responses before it runs shutdown code, so an endless stream would block stopping and `fastapi dev` reloads. The lifespan therefore wraps uvicorn's signal handlers and ends registered streams first. Every streaming endpoint must wrap its loop in `end_on_shutdown(...)`. The lifespan then stops the phone sound; mirror windows stay open when only the sidecar stops.

`entrypoint.py` uses the selector event loop on Windows, because the default loop can hang on stopping after a client resets its connection.

## Add an action

1. Describe what it needs as a port in `domain/<feature>/ports.py`.
2. Add a use case class in `application/<feature>/`.
3. Implement the port in `infrastructure/`.
4. Add schemas, a handler and a provider in `api/`.
5. Test the use case with an in-memory fake, and the adapter with a fake executable.

`GET /scrcpy/version` is the example to follow. `GET /health` calls infrastructure directly and is a known exception, not a pattern.

Related: [Running scrcpy processes](../integrations/scrcpy-processes.md), [Storage](../concepts/storage.md), [Testing and CI](../operations/testing.md).
