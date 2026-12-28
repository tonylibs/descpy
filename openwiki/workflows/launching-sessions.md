---
type: workflow
title: Launching Mirror, Dex, Camera and apps
description: How Flutter-originated launches become typed sidecar requests and scrcpy processes, including template selection, app validation, and observed startup failures.
tags: [mirror, dex, camera, apps, templates, workflow]
verified:
  - by: openwiki/0.11.0
    at: 2026-12-28T18:33:44.769Z
sources:
  - id: openwiki-source-50d8bbea8d88b1e9f333707c
    resource: repo://descpy-api/src/descpy_api/api/errors.py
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
  - id: openwiki-source-026dd9cb8a508fb75f4267ba
    resource: repo://descpy-api/src/descpy_api/application/devices/require_android.py
  - id: openwiki-source-dc0dc61bd9ac315ef46ef987
    resource: repo://descpy-api/src/descpy_api/application/dex/run_dex.py
  - id: openwiki-source-c1ae8fafcced84e15723fe97
    resource: repo://descpy-api/src/descpy_api/application/mirror/run_mirror.py
  - id: openwiki-source-de4e6974147fc1518b727f43
    resource: repo://descpy-api/src/descpy_api/domain/apps/options.py
  - id: openwiki-source-0c851bd1350beac946157c50
    resource: repo://descpy-api/src/descpy_api/domain/camera/entities.py
  - id: openwiki-source-bfadccd60d0a628d902faa78
    resource: repo://descpy-api/src/descpy_api/domain/templates/entities.py
  - id: openwiki-source-3d092a4040b28c38b71fb40d
    resource: repo://descpy-api/src/descpy_api/infrastructure/scrcpy/adapter.py
  - id: openwiki-source-dae6f09ca2771d9a82fb6b0a
    resource: repo://descpy-api/tests/application/test_camera_use_cases.py
  - id: openwiki-source-52e0d0511c26c888cf910c7e
    resource: repo://descpy-app/lib/features/apps/data/http_apps_repository.dart
  - id: openwiki-source-fd999b3f6b7d67fe819dfdd4
    resource: repo://descpy-app/lib/features/apps/presentation/bloc/apps_bloc.dart
  - id: openwiki-source-5c1c423c913e7d5e336a939a
    resource: repo://descpy-app/lib/features/apps/presentation/bloc/templates_bloc.dart
generated: { by: "openwiki/0.11.0", at: "2026-12-28T18:33:44.769Z" }
---

# Launching Mirror, Dex, Camera and apps

Mirror, Dex, Camera, and an individual Android app are separate launch paths, but each turns typed settings into scrcpy options for one device. A successful request means only what that path can establish at its response boundary; it is not a guarantee that a picture is visible or that a window will remain open.

| Launch | Launch outcome at the API boundary |
|---|---|
| Mirror or Dex | scrcpy was requested with compiled, typed settings. |
| Camera | no camera-start error was observed during the watched startup period. |
| App window | scrcpy was requested for a validated package with the template supplied by Flutter. |

## Built-in feature launches

Mirror and Dex convert their feature settings to a [Scrcpy Profiler](../concepts/scrcpy-profiler.md), bind the device serial while compiling the resulting options, launch scrcpy, and only then save the settings. A settings-storage failure is logged after the launch and does not turn that already-started launch into a client failure ([`RunMirror`](../../descpy-api/src/descpy_api/application/mirror/run_mirror.py#L16-L25), [`RunDex`](../../descpy-api/src/descpy_api/application/dex/run_dex.py#L16-L25)).

Camera adds an Android-version preflight: it requires API level 31, Android 12, before it calls the launcher ([`RunCamera`](../../descpy-api/src/descpy_api/application/camera/run_camera.py#L31-L36)). Its route is `POST /camera/run`; an older device is `409`, a device that does not answer or an unopened camera is `502`, unavailable adb or scrcpy is `503`, and `202` is returned only after `RunCamera` completes ([camera router](../../descpy-api/src/descpy_api/api/routers/camera.py#L32-L65), [error mapping](../../descpy-api/src/descpy_api/api/errors.py#L24-L43)).

The Camera launcher is deliberately watched. If scrcpy exits with a `ToolExecutionError` during that start, `RunCamera` logs the technical error and raises one user-facing message. Only after the watched launch succeeds does it attempt to save settings; a save failure is logged and ignored ([`RunCamera`](../../descpy-api/src/descpy_api/application/camera/run_camera.py#L37-L49)). The route documents a ten-second observation interval: therefore `202 Accepted` means no failure was seen in that interval, **not** that camera video is visible ([camera router](../../descpy-api/src/descpy_api/api/routers/camera.py#L55-L65)).

## Templates are picker state, not a launch default

An app template is a named group of app-window choices. Built-in `Default` has ID 0 and is defined rather than stored; it is the only first-use template, while the first user-created template has ID 1 ([sidecar architecture](../../descpy-api/ARCHITECTURE.md#L197-L217), [template API tests](../../descpy-api/tests/test_templates_api.py#L36-L53)). The template selected in the Flutter picker is persisted independently from an app launch. `TemplatesBloc` optimistically changes the visible selection, serializes writes so the final user selection is saved last, and preserves a selection that could not yet be saved while it still exists in a reloaded list. It selects a newly created template and reloads after a failed save or delete because the sidecar may have completed the change before its response was lost ([`TemplatesBloc`](../../descpy-app/lib/features/apps/presentation/bloc/templates_bloc.dart#L74-L119), [`TemplatesBloc`](../../descpy-app/lib/features/apps/presentation/bloc/templates_bloc.dart#L176-L279)). The template API test establishes first-use Default, creation order, persisted selection, and reset to Default when a selected template is deleted ([template API tests](../../descpy-api/tests/test_templates_api.py#L36-L53), [selection and deletion](../../descpy-api/tests/test_templates_api.py#L58-L73)).

That persisted picker selection is **not** read by `POST /apps/run`. The click event supplies a template to `AppsBloc`; Flutter omits `template_id` when it is the built-in template and sends the selected user template ID otherwise ([`AppsBloc`](../../descpy-app/lib/features/apps/presentation/bloc/apps_bloc.dart#L152-L161)). `RunApp` defaults an omitted ID to `DEFAULT_TEMPLATE_ID`, resolves that default directly without accessing the template store, and looks up any user template before listing apps or launching scrcpy ([`RunApp`](../../descpy-api/src/descpy_api/application/apps/run_app.py#L27-L47)). Consequently, Default launches can work while template storage is broken, while a requested user template cannot ([app use-case tests](../../descpy-api/tests/test_apps_use_cases.py#L186-L195)).

```mermaid
sequenceDiagram
    participant UI as Flutter app tile
    participant Templates as TemplatesBloc
    participant Apps as AppsBloc
    participant API as Sidecar API
    participant Runner as RunApp
    participant Store as Template store
    participant Known as Known apps
    participant Scrcpy as scrcpy launcher

    UI->>Templates: pick template
    Templates->>API: persist picker selection
    UI->>Apps: open app with selected template
    Apps->>API: POST apps run with explicit user ID or no ID
    API->>Runner: execute serial and package
    alt no template ID
        Runner->>Runner: use built-in Default
    else user template ID
        Runner->>Store: resolve supplied template
        Store-->>Runner: template
    end
    Runner->>Known: find package for device
    alt package not remembered
        Runner->>Runner: refresh app list once
    end
    Runner->>Scrcpy: launch compiled app options
    API-->>Apps: accepted or error
```

This sequence distinguishes persisting the picker selection from supplying a template for this particular launch.

## App-window validation and compilation

`RunApp` resolves the requested template first. It accepts a package only when it is in the remembered app list for the requested serial; on a miss it refreshes that device’s list once, then raises `AppNotFoundError` if still absent. A failed template lookup therefore opens and lists nothing ([`RunApp`](../../descpy-api/src/descpy_api/application/apps/run_app.py#L27-L47), [use-case tests](../../descpy-api/tests/test_apps_use_cases.py#L175-L195)).

The template settings produce the profiler configuration; only server-selected app data adds the app package and window title. `StartAppDecorator` sets `start_app`, prefixing the package with `+` for `OnOpen.RESTART`. The title is derived from the remembered app name, strips NUL characters, is capped at 200 characters, and falls back to the package ([app options](../../descpy-api/src/descpy_api/domain/apps/options.py#L12-L44)). This keeps client-provided text from becoming an arbitrary scrcpy package or title.

The Apps bloc marks an app opening before the request and holds that state for at least three seconds because the sidecar answers before a window is available. It drops a result when the launch target changed, checks service health after a sidecar failure, and records the app plus the supplied template for retry ([`AppsBloc`](../../descpy-app/lib/features/apps/presentation/bloc/apps_bloc.dart#L21-L25), [`AppsBloc`](../../descpy-app/lib/features/apps/presentation/bloc/apps_bloc.dart#L143-L178)).

## Shared sound boundary

Window audio may cause the shared `PhoneSound` scrcpy process to serve a device’s windows; dedicated Audio is not a session-launch path on this page. See [Phone audio](phone-audio.md) for its lifecycle and user-visible behavior, and [scrcpy processes](../integrations/scrcpy-processes.md) for process integration.

## Safe changes

For a new Mirror, Dex, or Camera setting, carry the typed setting through its feature model and profiler conversion before launch. For an app-window setting, carry it through template settings and the Flutter template draft, while preserving the separation between persisted picker state and the template explicitly supplied to `RunApp`. Keep app package and title derivation server-side, after device-specific known-app validation. See [storage](../concepts/storage.md) for persistence concerns.
