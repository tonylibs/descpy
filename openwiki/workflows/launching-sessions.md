---
type: workflow
title: Launching Mirror, Dex, Camera and apps
description: Trace a launch from the Flutter UI through typed sidecar requests to scrcpy, including app templates, persistent selection, validation, and failure behavior.
tags: [mirror, dex, camera, apps, templates, workflow]
verified:
  - by: openwiki/0.11.0
    at: 2026-12-28T18:08:56.856Z
sources:
  - id: openwiki-source-b907cb42f6f974d6e75f4243
    resource: repo://descpy-api/src/descpy_api/api/routers/camera.py
  - id: openwiki-source-70d59b5c5c429707d742e224
    resource: repo://descpy-api/src/descpy_api/api/routers/templates.py
  - id: openwiki-source-f6022f8a0f489c0fa0e67f19
    resource: repo://descpy-api/src/descpy_api/api/schemas/apps.py
  - id: openwiki-source-3f74339724d552e10cd68409
    resource: repo://descpy-api/src/descpy_api/application/apps/run_app.py
  - id: openwiki-source-98fc6d6ef1f0583f68f66d68
    resource: repo://descpy-api/src/descpy_api/application/camera/run_camera.py
  - id: openwiki-source-c1ae8fafcced84e15723fe97
    resource: repo://descpy-api/src/descpy_api/application/mirror/run_mirror.py
  - id: openwiki-source-de4e6974147fc1518b727f43
    resource: repo://descpy-api/src/descpy_api/domain/apps/options.py
  - id: openwiki-source-0c851bd1350beac946157c50
    resource: repo://descpy-api/src/descpy_api/domain/camera/entities.py
  - id: openwiki-source-bfadccd60d0a628d902faa78
    resource: repo://descpy-api/src/descpy_api/domain/templates/entities.py
  - id: openwiki-source-4addde3927f5dd6547ea544d
    resource: repo://descpy-api/src/descpy_api/infrastructure/adb/app_icons.py
  - id: openwiki-source-3d092a4040b28c38b71fb40d
    resource: repo://descpy-api/src/descpy_api/infrastructure/scrcpy/adapter.py
  - id: openwiki-source-52e0d0511c26c888cf910c7e
    resource: repo://descpy-app/lib/features/apps/data/http_apps_repository.dart
  - id: openwiki-source-8bc89fbcb643535d0317d63b
    resource: repo://descpy-app/lib/features/apps/presentation/apps_section.dart
  - id: openwiki-source-fd999b3f6b7d67fe819dfdd4
    resource: repo://descpy-app/lib/features/apps/presentation/bloc/apps_bloc.dart
  - id: openwiki-source-5c1c423c913e7d5e336a939a
    resource: repo://descpy-app/lib/features/apps/presentation/bloc/templates_bloc.dart
  - id: openwiki-source-3da53336e345a3d6ac5aca64
    resource: repo://descpy-icon-provider/src/app/descpy/iconprovider/IconProvider.java
generated: { by: "openwiki/0.11.0", at: "2026-12-28T18:08:56.856Z" }
---

# Launching Mirror, Dex, Camera and apps

| Feature | Request | Result of an accepted request |
|---|---|---|
| Mirror | `POST /mirror/run` | scrcpy launch has been requested |
| Dex | `POST /dex/run` | scrcpy launch has been requested |
| Camera | `POST /camera/run` | no early camera-start failure was seen |
| Apps | `POST /apps/run` | a separately configured app window launch has been requested |

An acceptance response does not mean that a picture is visible or that the window will remain open. The app-specific request is `202 Accepted`; it denotes that launch was started, not that the target is running.

## Mirror, Dex, and Camera

Mirror and Dex load their saved settings into a draft, send the resolved settings and device serial, compile them through the [Scrcpy Profiler](../concepts/scrcpy-profiler.md), and launch scrcpy. They persist settings only after launching; a later storage failure is logged rather than turning a successfully started launch into a client failure.

Camera has distinct preflight and start semantics. The sidecar rejects devices below Android API level 31 before launch. Because an occupied camera can make scrcpy exit only shortly after it starts, the Camera route watches the process for up to ten seconds: `202` says that no failure was observed in that interval, not that video is visible.

## App templates and picker

A template is a named set of settings for an app window: starting size, close and open behavior, keyboard placement, audio, and quality. Those settings produce a virtual display configuration, video and audio settings, and `keep_active`; the app package itself is deliberately added only at launch time.

`Default` is a built-in template with ID `0`; user-template IDs start at `1`. It is returned first in `GET /templates`, cannot be edited or deleted, and is never stored. The server exposes a complete template workflow:

- `POST /templates` creates a named template without picking it.
- `PUT /templates/{template_id}` replaces a user template’s name and all settings; windows already opened are unchanged.
- `DELETE /templates/{template_id}` deletes a user template and makes `Default` the selected template if the deleted template was selected.
- `PUT /templates/selected` persists the picker choice. The choice is client-facing state, **not** an API-side default for app launches.

The Flutter `TemplatesBloc` loads the list when Apps is ready, optimistically changes the picker, then saves selections serially so that the last choice wins. It creates or edits through the template endpoints, selects a newly created template, and reloads after a failed save or delete because the server may have applied a change even when its response was lost. A `409` name conflict is rendered as a name-specific result; other sidecar failures trigger a health check.

### Picked template versus supplied template

The persistent picker determines which `AppTemplate` the UI passes to an app-tile click. It is not read by `POST /apps/run`. The request body has an optional `template_id`:

- For the built-in `Default`, Flutter omits `template_id`; the request schema and `RunApp` default it to ID `0`.
- For a user template, Flutter sends that template’s ID explicitly.
- `RunApp` resolves an explicit user ID before listing apps or starting scrcpy. A missing user template is a `404`, and a database failure while resolving it is a `503`.
- ID `0` is resolved directly to the built-in `DEFAULT_TEMPLATE`, without touching the template store. Thus Default app launches still work when the template database is unavailable.

```mermaid
sequenceDiagram
    participant UI as Flutter Apps UI
    participant TB as TemplatesBloc
    participant API as Sidecar API
    participant Runner as RunApp
    participant Store as Template store
    participant Known as Known apps
    participant Scrcpy as scrcpy launcher

    UI->>TB: pick template
    TB->>API: PUT templates selected
    UI->>API: POST apps run with serial package and optional template_id
    API->>Runner: execute request
    alt Default or omitted ID
        Runner->>Runner: use built in Default
    else User template ID
        Runner->>Store: get template
        Store-->>Runner: template or error
    end
    Runner->>Known: find package for serial
    alt App is absent from remembered list
        Runner->>API: list apps through use case
        API-->>Runner: refreshed remembered list
    end
    Runner->>Scrcpy: launch compiled app options
    Scrcpy-->>Runner: launch requested
    Runner-->>API: complete
    API-->>UI: 202 Accepted
```

This diagram shows that the picked template is first persisted separately, while each app launch supplies its chosen user-template ID or relies on the built-in fallback.

## Opening an app

`RunApp` first resolves the requested template, then permits only a package found in the device-specific remembered app list. When the package is absent, it lists the device again once before returning an app-not-found failure. This prevents the client from supplying an arbitrary package to scrcpy while still allowing an app installed after the previous listing.

For a known app, the sidecar derives the window title from the remembered app name rather than client text: it removes NUL characters, limits the value to 200 characters, and falls back to the package when no name remains. `StartAppDecorator` adds `start_app` to the compiled settings for that launch; an `on_open` setting of `restart` prefixes the package as scrcpy requires.

The Flutter repository posts `serial`, `package`, and only a non-default `template_id`, with a 35-second timeout because an opening request may need to list applications first. The Apps bloc marks a tile as opening immediately and retains that state for at least three seconds because the sidecar answers before the window appears. It ignores stale results when the target device changes. On failure it shows “Couldn't open …”, offers a retry using the same template, refreshes templates in case the template was deleted elsewhere, and runs a health check; it does not expose raw sidecar error text in the tile UI.

## Listing and icons

`GET /devices/{serial}/apps` can take up to 30 seconds. The sidecar remembers device-specific results; an app launch uses that cache but refreshes it on a cache miss. The Flutter Apps bloc separately retains lists by serial, so it can display the previous list while a refresh is in flight and keep it usable if that refresh fails.

Icons are optional. The UI requests them with `POST /devices/{serial}/apps/icons`, batches only non-sleeping listed apps, and sets `x-descpy-app-icons: 1`; the route refuses requests without that explicit header. Missing or unreadable icons fall back to letter tiles rather than failing the app list. The optional `descpy-icon-provider` Android helper is not installed by descpy and answers only the debugging shell.

## Failure and extension boundaries

App and template routes reject browser-page requests because application lists and opening apps are local privileged operations. Template routes report unavailable storage as `503`; template lookup for a non-default app launch shares that failure path. An unknown app or requested template is `404`. The client treats sidecar failures as a reason to check service health and disables opening when no ready device or healthy service is available.

When adding an app-window setting, model it in the template settings and its profiler conversion, expose it in the typed template schema and Flutter draft, and preserve the rule that only the server-selected known app contributes the package and title. Changes to process start behavior belong behind the [scrcpy process integration](../integrations/scrcpy-processes.md); storage behavior belongs with [storage](../concepts/storage.md).

## Verification focus

Backend tests cover remembered-list refreshes, per-device validation, Default’s database-free fallback, user-template lookup before listing, and title sanitization. Template API tests cover the built-in Default, creation and full replacement, selection persistence, deletion fallback, conflicts, validation, and database failures. Flutter widget tests cover opening states, retries, stale device changes, cached lists, sleeping apps, and failure messages.
