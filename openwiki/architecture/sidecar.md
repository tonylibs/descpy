---
type: architecture
title: Sidecar layers and HTTP API
description: FastAPI composition for the descpy sidecar, including typed app and template endpoints, dependency ownership, error responses, and shutdown behavior.
tags: [python, fastapi, sidecar, api, architecture]
verified:
  - by: openwiki/0.11.0
    at: 2026-12-28T18:08:56.856Z
sources:
  - id: openwiki-source-4ffddcc97ea5da7fa1c1032c
    resource: repo://descpy-api/src/descpy_api/api/deps.py
  - id: openwiki-source-50d8bbea8d88b1e9f333707c
    resource: repo://descpy-api/src/descpy_api/api/errors.py
  - id: openwiki-source-4a3d45690a21402fbfefea2a
    resource: repo://descpy-api/src/descpy_api/api/lifespan.py
  - id: openwiki-source-e2cf5c417ab031e5ccd82351
    resource: repo://descpy-api/src/descpy_api/api/routers/apps.py
  - id: openwiki-source-70d59b5c5c429707d742e224
    resource: repo://descpy-api/src/descpy_api/api/routers/templates.py
  - id: openwiki-source-f6022f8a0f489c0fa0e67f19
    resource: repo://descpy-api/src/descpy_api/api/schemas/apps.py
  - id: openwiki-source-52abc21d97fa5faea07f5f0e
    resource: repo://descpy-api/src/descpy_api/api/schemas/templates.py
  - id: openwiki-source-9c95fc3c38e881c96bc49d73
    resource: repo://descpy-api/src/descpy_api/api/shutdown.py
  - id: openwiki-source-bceb4acb48e22d2c7ac148e1
    resource: repo://descpy-api/src/descpy_api/api/web_pages.py
  - id: openwiki-source-bfd857a796c941eb666031b3
    resource: repo://descpy-api/src/descpy_api/main.py
  - id: openwiki-source-c9140ff5bc1bedae53be83ad
    resource: repo://descpy-api/tests/test_router.py
  - id: openwiki-source-f4b7b5f624376818db714e02
    resource: repo://descpy-api/tests/test_templates_api.py
generated: { by: "openwiki/0.11.0", at: "2026-12-28T18:08:56.856Z" }
---

# Sidecar layers and HTTP API

`descpy-api` is the HTTP boundary around application use cases and infrastructure adapters. The FastAPI application in [main.py](../../descpy-api/src/descpy_api/main.py) installs shared error handlers and includes the active routers. Its handlers accept typed request data, obtain a use case through FastAPI dependencies, execute it, and translate the result into a typed response or an intentionally sparse error response.

## Composition and ownership

[deps.py](../../descpy-api/src/descpy_api/api/deps.py) is the composition root for request handlers. It constructs short-lived runners, adapters, repositories, and application use cases through `Depends`, which keeps handlers focused on HTTP translation and makes providers the extension point for wiring a new use case.

Some state must be shared rather than rebuilt per request:

- `AdbServer` is cached per tools-manifest path so concurrent requests use one server owner.
- `StartQueue` and `PhoneSound` are process-wide instances: starts serialize and each phone is heard once.
- `InMemoryKnownApps` is cached so app-icon and app-run operations can use the remembered app list.
- `SqliteBase` is cached per data directory, allowing database checking and upgrades once per folder; template, mirror, dex, and camera repositories receive that base.

```mermaid
sequenceDiagram
    participant Client
    participant Router
    participant Providers
    participant UseCase as Application use case
    participant Adapter
    Client->>Router: typed HTTP request
    Router->>Providers: resolve dependencies
    Providers->>UseCase: construct with adapters
    Router->>UseCase: execute
    UseCase->>Adapter: port operation
    Adapter-->>UseCase: result or domain error
    UseCase-->>Router: result
    Router-->>Client: typed response or mapped error
```

This shows the handler-to-use-case dependency composition used by the active routers.

## Typed public API

### Apps

The [apps router](../../descpy-api/src/descpy_api/api/routers/apps.py) exposes the device-app workflow:

| Endpoint | Behavior |
|---|---|
| `GET /devices/{serial}/apps` | Lists apps on a device that can be opened. |
| `POST /devices/{serial}/apps/icons` | Returns icons for up to twelve apps already listed for that device. It requires `x-descpy-app-icons: 1` and marks the response `no-store`. |
| `POST /apps/run` | Starts an app window and returns `202 Accepted`; that means the launch was started, not that a window is running. |

The router applies `reject_web_pages` to all of these routes. It returns `403` for a non-local host or a foreign `Origin`, but does not stop other local programs; that would require the separate per-launch token. The icon endpoint adds its explicit request header because ordinary web forms and resource tags cannot set it; this is a browser-request safeguard, not authentication.

### Templates

The [templates router](../../descpy-api/src/descpy_api/api/routers/templates.py) is the persisted configuration API. Every route has the same web-page rejection dependency.

| Endpoint | Success | Meaning |
|---|---:|---|
| `GET /templates` | 200 | Lists templates, with built-in `Default` first, and the selected template ID. |
| `POST /templates` | 201 | Creates a user template without selecting it. |
| `PUT /templates/selected` | 204 | Selects a template; this selection does not affect `POST /apps/run`, which names its template explicitly. |
| `PUT /templates/{template_id}` | 200 | Replaces a user template’s name and settings. |
| `DELETE /templates/{template_id}` | 204 | Deletes a user template; deleting the selected template reselects `Default`. |

User template path IDs start at `1`; consequently the built-in `Default` template (ID `0`) cannot be updated or deleted. Create requests require a name but can use default settings; updates require every setting. The API tests exercise the real SQLite implementation, including first use, selection reset, validation, and its OpenAPI response declarations ([test_templates_api.py](../../descpy-api/tests/test_templates_api.py)).

`/sessions` and `/events` are included as reserved routers but currently expose no endpoints; requests to either path return FastAPI’s 404 ([test_router.py](../../descpy-api/tests/test_router.py)).

## Errors, validation, and client safety

[errors.py](../../descpy-api/src/descpy_api/api/errors.py) centralizes exception handling. Tool availability maps to `503`, tool execution to `502`, missing apps or templates to `404`, and unsupported devices or duplicate template names to `409`. A `StorageError` is logged server-side but responds only with `503` and `{"detail": "storage unavailable"}`. This keeps raw tool output, SQL, and database details out of client-facing errors.

FastAPI request-validation failures return `422`. The custom validation handler serializes Pydantic’s error structure safely even when an input JSON string contains an unpaired surrogate. The template API confirms that invalid requests do not change stored state, and that its database failures remain the fixed, detail-free `503` response.

## Shutdown behavior

The app uses [lifespan.py](../../descpy-api/src/descpy_api/api/lifespan.py). During shutdown it enters `end_streams_on_shutdown`, then closes the shared `PhoneSound` in a `finally` block. The helper wraps Uvicorn’s installed signal handlers and invokes registered stream enders before the server waits for open responses; streaming endpoints must register their loop with `end_on_shutdown(...)`. Phone windows themselves remain open when only the sidecar stops.

## Safe extension points

To add an HTTP action, keep protocol and business behavior outside the router, then:

1. Add or reuse an application use case and its infrastructure adapter.
2. Wire the adapter and use case in [deps.py](../../descpy-api/src/descpy_api/api/deps.py), preserving the existing lifetime rules for shared resources.
3. Define strict request/response schemas and add a small router handler that depends on the provider.
4. Declare meaningful documented error responses and map any new domain error in [errors.py](../../descpy-api/src/descpy_api/api/errors.py). Never place raw tool, SQL, or database output in `detail`.
5. Add API tests for success, validation, authorization-like web-page rejection where applicable, and sanitized failure responses.

Related: [Flutter app](flutter-app.md), [System overview](system-overview.md), [Storage](../concepts/storage.md), [scrcpy profiler](../concepts/scrcpy-profiler.md), and [Launching sessions](../workflows/launching-sessions.md).
