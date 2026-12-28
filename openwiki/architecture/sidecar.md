---
type: "Reference"
title: "Sidecar layers and HTTP API"
openwiki_generated: true
verified:
  - by: openwiki/0.11.0
    at: 2026-12-28T18:33:44.769Z
sources:
  - id: openwiki-source-1ee342b1b298559774691bda
    resource: repo://descpy-api/ARCHITECTURE.md
  - id: openwiki-source-4ffddcc97ea5da7fa1c1032c
    resource: repo://descpy-api/src/descpy_api/api/deps.py
  - id: openwiki-source-50d8bbea8d88b1e9f333707c
    resource: repo://descpy-api/src/descpy_api/api/errors.py
  - id: openwiki-source-4a3d45690a21402fbfefea2a
    resource: repo://descpy-api/src/descpy_api/api/lifespan.py
  - id: openwiki-source-e2cf5c417ab031e5ccd82351
    resource: repo://descpy-api/src/descpy_api/api/routers/apps.py
  - id: openwiki-source-b3477679e7e1b8711d9a91b2
    resource: repo://descpy-api/src/descpy_api/api/routers/audio.py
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
  - id: openwiki-source-077114daf250dfefae6eaa9c
    resource: repo://descpy-api/tests/test_audio_api.py
  - id: openwiki-source-c9140ff5bc1bedae53be83ad
    resource: repo://descpy-api/tests/test_router.py
  - id: openwiki-source-67936ab4e730825bbc062f98
    resource: repo://descpy-api/tests/test_shutdown.py
  - id: openwiki-source-f4b7b5f624376818db714e02
    resource: repo://descpy-api/tests/test_templates_api.py
generated: { by: "openwiki/0.11.0", at: "2026-12-28T18:33:44.769Z" }
---


# Sidecar layers and HTTP API

`descpy-api` is the HTTP boundary around application use cases and infrastructure adapters. Its four-layer design keeps imports inward: domain entities, errors, and ports have no infrastructure dependency; application use cases depend on the domain; infrastructure implements ports; and `api/` may compose all layers ([ARCHITECTURE.md](../../descpy-api/ARCHITECTURE.md)). The architecture tests enforce these boundaries.

## Composition and dependency ownership

[main.py](../../descpy-api/src/descpy_api/main.py) creates the FastAPI app with its lifespan, installs centralized error handlers, and includes routers. Providers in [api/deps.py](../../descpy-api/src/descpy_api/api/deps.py) use ordinary constructors and FastAPI `Depends`; there is no DI container. Most providers construct runners, adapters, repositories, and use cases per request so that settings overrides take effect, while a small, explicit set of resources is process-scoped.

| Resource | Supported lifetime and reason |
|---|---|
| `AdbServer` | Cached by tools-manifest path. Concurrent requests sharing a manifest use one server owner, avoiding two requests starting adb independently. |
| `StartQueue` | One eagerly created process-wide queue. It serializes all starts. |
| `PhoneSound` | One eagerly created process-wide instance so each phone is heard once; the lifespan closes it when the sidecar stops. |
| `InMemoryKnownApps` | Cached process-wide, retaining the app list used by app operations. |
| `SqliteBase` | Cached by data directory, so a database folder is checked and upgraded once; request-scoped repositories receive that base. |

```mermaid
sequenceDiagram
    participant Client
    participant Router
    participant Providers
    participant UseCase as ApplicationUseCase
    participant Adapter
    Client->>Router: typed HTTP request
    Router->>Providers: resolve Depends providers
    Providers->>UseCase: construct with adapter
    Router->>UseCase: execute action
    UseCase->>Adapter: call domain port
    Adapter-->>UseCase: result or domain error
    UseCase-->>Router: result
    Router-->>Client: typed response or mapped error
```

This is the request path: FastAPI resolves providers before a router calls an application use case, which reaches infrastructure through its port.

## HTTP domains

The composed application has active health, devices, apps, scrcpy, mirror, dex, camera, audio, and templates routers. `sessions` and `events` are deliberately included reserved routers with no endpoints, so `/sessions` and `/events` return FastAPI’s `404` until they acquire routes.

### Apps and templates

The Apps routes cover listing device apps, fetching icons for already listed apps, and asynchronously launching an app window. A launch returning `202 Accepted` means it was started, not that the window is already running. The Templates routes provide persisted named launch settings, including listing, creating, selecting, updating, and deleting user templates. The built-in `Default` template has ID `0`, is not stored, and cannot be updated or deleted ([ARCHITECTURE.md](../../descpy-api/ARCHITECTURE.md#templates)).

### Audio

The [audio router](../../descpy-api/src/descpy_api/api/routers/audio.py) provides a typed domain for phone sound without a window:

| Endpoint | Result |
|---|---|
| `POST /audio/start` | Starts audio asynchronously and returns `202`; clients should use the event feed to learn whether playback actually begins. |
| `POST /audio/stop` | Turns audio off and returns `204`; sound can remain while an open window still plays it. |
| `POST /audio/button` | Sends a supported media-button action and returns `204`. It returns a conflict if that phone’s audio is off. |
| `GET /devices/{serial}/audio/events` | Server-sent events for the current audio state and changes. The feed ends when the client leaves or the sidecar stops. |

Audio start is idempotent for an already playing phone: tests verify that two start calls create one windowless scrcpy audio process. Requests accept only a validated device serial and, for buttons, a known button; invalid input is rejected before tool calls.

## Browser-page protection

The API routers that opt in—including Audio—apply `reject_web_pages`. The guard allows only `localhost` or `127.0.0.1` hosts and rejects a supplied `Origin` unless it exactly matches the request’s own scheme and netloc. It returns `403` for a non-local host or foreign origin. This prevents browser pages from calling the local API through cross-site requests and DNS rebinding, but does not authenticate other local programs; that requires the separate per-launch token.

## Errors and validation

[api/errors.py](../../descpy-api/src/descpy_api/api/errors.py) maps domain errors to HTTP responses: `ToolUnavailableError` to `503`, `ToolExecutionError` to `502`, and `AppNotFoundError` or `TemplateNotFoundError` to `404`. `UnsupportedDeviceError`, `AudioOffError`, and `TemplateNameTakenError` map to `409`. `StorageError` is logged server-side and returns `503` with the fixed body `{"detail":"storage unavailable"}`, rather than database detail.

Request validation returns `422`. The custom handler encodes Pydantic errors before serializing them, so a JSON input containing an unpaired surrogate does not make FastAPI’s normal error rendering fail. Domain-handler details likewise exclude raw tool output and SQL.

## Stream-aware shutdown

The FastAPI lifespan enters `end_streams_on_shutdown` and closes the process-wide `PhoneSound` in `finally`. The shutdown helper temporarily wraps installed signal handlers in the main thread; it first invokes each registered open-stream ender and then delegates to the original server handler. A stream registers its closer with `end_on_shutdown(...)` only while it is open; closed streams are deregistered and are not closed again.

The Audio event handler registers `feed.close` for this mechanism. This causes an open SSE feed to finish during sidecar shutdown, and only then does the lifespan close phone audio. Stopping the sidecar therefore ends shared sound, while phone windows remain open.

## Extending the API safely

1. Define or reuse a domain port, entity, and domain error, then an application use case with `execute()`.
2. Implement the port in infrastructure; keep tool arguments, parsing, and storage there rather than in a router.
3. Add a `deps.py` provider that constructs the adapter and use case. Share only resources with an explicit supported lifetime.
4. Add strict request and response schemas plus a thin router handler, and apply `reject_web_pages` where the endpoint is a browser-page risk.
5. Map new domain errors in [api/errors.py](../../descpy-api/src/descpy_api/api/errors.py), preserving sanitized client detail, and test success, validation, page rejection, errors, and shutdown where relevant.

Related: [Flutter app](flutter-app.md), [System overview](system-overview.md), [Storage](../concepts/storage.md), [Device tracking](../workflows/device-tracking.md), [Launching sessions](../workflows/launching-sessions.md), and [Phone audio](../workflows/phone-audio.md).
