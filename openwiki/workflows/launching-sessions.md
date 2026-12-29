---
type: workflow
title: Launching Mirror, Dex, Camera, and apps
description: Typed Mirror, Dex, Camera, and app-window launches compile feature or template settings into scrcpy options. It distinguishes persisted template-picker state from the template identifier used for one app launch and explains the asynchronous response boundary.
tags: [mirror, dex, camera, apps, templates, workflow]
verified:
  - by: openwiki/0.11.0
    at: 2026-12-29T15:36:42.550Z
sources:
  - id: openwiki-source-50d8bbea8d88b1e9f333707c
    resource: repo://descpy-api/src/descpy_api/api/errors.py
  - id: openwiki-source-e2cf5c417ab031e5ccd82351
    resource: repo://descpy-api/src/descpy_api/api/routers/apps.py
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
  - id: openwiki-source-69e00bb2323e1e35e5817809
    resource: repo://descpy-api/src/descpy_api/domain/dex/entities.py
  - id: openwiki-source-68d1ba73c661f37c8cbcf4de
    resource: repo://descpy-api/src/descpy_api/domain/mirror/entities.py
  - id: openwiki-source-bfadccd60d0a628d902faa78
    resource: repo://descpy-api/src/descpy_api/domain/templates/entities.py
  - id: openwiki-source-3d092a4040b28c38b71fb40d
    resource: repo://descpy-api/src/descpy_api/infrastructure/scrcpy/adapter.py
  - id: openwiki-source-dae6f09ca2771d9a82fb6b0a
    resource: repo://descpy-api/tests/application/test_camera_use_cases.py
  - id: openwiki-source-d7a198813f7204a80c4ba771
    resource: repo://descpy-api/tests/test_templates_domain.py
  - id: openwiki-source-52e0d0511c26c888cf910c7e
    resource: repo://descpy-app/lib/features/apps/data/http_apps_repository.dart
  - id: openwiki-source-fd999b3f6b7d67fe819dfdd4
    resource: repo://descpy-app/lib/features/apps/presentation/bloc/apps_bloc.dart
  - id: openwiki-source-5c1c423c913e7d5e336a939a
    resource: repo://descpy-app/lib/features/apps/presentation/bloc/templates_bloc.dart
generated: { by: "openwiki/0.11.0", at: "2026-12-29T15:36:42.550Z" }
---

# Launching Mirror, Dex, Camera, and apps

Mirror, Dex, Camera, and an Android app window are separate typed launch paths. Each creates scrcpy options for a device, but an accepted request is **not** a session record and does not prove that a usable window or visible picture exists: an ordinary scrcpy launch returns after starting the process, while Camera alone watches its process briefly.

## Typed feature profiles

The built-in features keep their user settings in feature-specific immutable settings objects and convert them to a `Profiler`:

- `MirrorSettings` targets a display, applies a complete quality preset, optional audio, screen-awake and screen-off behavior, and window mode. It rejects a Boolean display ID and constrains a numeric one to the non-negative signed 32-bit range ([Mirror entities](../../descpy-api/src/descpy_api/domain/mirror/entities.py#L12-L18), [profile construction](../../descpy-api/src/descpy_api/domain/mirror/entities.py#L37-L65)).
- `DexSettings` creates a virtual display at the selected resolution and density, configures close behavior and phone keyboard fallback, then applies audio and window mode ([Dex entities](../../descpy-api/src/descpy_api/domain/dex/entities.py#L17-L52)).
- `CameraSettings` selects a facing camera and 16:9 capture, maps quality to a maximum size, applies rotation and optional microphone audio, and leaves control enabled for camera controls ([Camera entities](../../descpy-api/src/descpy_api/domain/camera/entities.py#L12-L16), [profile construction](../../descpy-api/src/descpy_api/domain/camera/entities.py#L37-L60)).

Stored values are parsed defensively: each settings type falls back field-by-field to defaults when a value is invalid ([Mirror entities](../../descpy-api/src/descpy_api/domain/mirror/entities.py#L67-L93), [Dex entities](../../descpy-api/src/descpy_api/domain/dex/entities.py#L54-L72), [Camera entities](../../descpy-api/src/descpy_api/domain/camera/entities.py#L62-L77)).

Mirror and Dex compile their profiles, launch scrcpy, then attempt to save the resolved settings. A later storage error is logged rather than returned because the launch has already happened ([RunMirror](../../descpy-api/src/descpy_api/application/mirror/run_mirror.py#L16-L25), [RunDex](../../descpy-api/src/descpy_api/application/dex/run_dex.py#L16-L25)). Camera first requires Android API level 31 (Android 12), performs its watched launch, and only then tries to save settings; a watched launch failure becomes a user-facing camera-open error, while a later save failure is logged ([RunCamera](../../descpy-api/src/descpy_api/application/camera/run_camera.py#L31-L49)).

## Template boundary for app windows

An app template contains a name and `TemplateSettings`; ID `0` is the built-in `Default` template and is never stored, while persisted user-template IDs begin at `1` ([template entities](../../descpy-api/src/descpy_api/domain/templates/entities.py#L112-L148)). `TemplateSettings.to_profiler()` builds the virtual-display, video, audio, and device profile but intentionally excludes the app: `on_open` belongs with the package passed to scrcpy ([template entities](../../descpy-api/src/descpy_api/domain/templates/entities.py#L62-L98)). The domain tests verify the complete Default argument set and that each template choice changes only its corresponding scrcpy options ([template domain tests](../../descpy-api/tests/test_templates_domain.py#L31-L101)).

For one `POST /apps/run`, `RunApp` receives a `template_id`, defaulting to `0`. The built-in Default is resolved in memory without accessing `TemplateStore`; any other ID is fetched from that store before the app is looked up or scrcpy is launched. Thus a Default launch can proceed if template storage is unavailable, whereas a requested user template cannot ([RunApp](../../descpy-api/src/descpy_api/application/apps/run_app.py#L26-L47)).

The picker persists its selected template separately. `TemplatesBloc` updates the visible pick optimistically and serializes selection writes so the latest pick is saved last; after a persistence failure it retains an unsaved pick only while that template remains in a refreshed list ([TemplatesBloc](../../descpy-app/lib/features/apps/presentation/bloc/templates_bloc.dart#L73-L123)). Creating a template selects it, and failed save or deletion triggers a reload because the server-side operation may have completed although its response was lost ([TemplatesBloc](../../descpy-app/lib/features/apps/presentation/bloc/templates_bloc.dart#L176-L279)). When an app is opened, `AppsBloc` supplies `null` for a built-in template—therefore omitting `template_id`—and supplies the selected user template’s ID otherwise ([AppsBloc](../../descpy-app/lib/features/apps/presentation/bloc/apps_bloc.dart#L143-L178)). Thus persistence of picker state is neither the source of Default nor an implicit server-side launch default: it is client state that chooses the explicit value for a particular click.

```mermaid
sequenceDiagram
    participant Tile as Flutter app tile
    participant Picker as TemplatesBloc
    participant Apps as AppsBloc
    participant API as Sidecar API
    participant Runner as RunApp
    participant Store as Template store
    participant Known as Known apps
    participant Scrcpy as scrcpy launcher

    Tile->>Picker: choose template
    Picker->>API: persist picker selection
    Tile->>Apps: open app with selected template
    Apps->>API: POST apps run with user ID or no ID for Default
    API->>Runner: execute serial package template ID
    alt built-in Default ID
        Runner->>Runner: resolve in memory
    else user template ID
        Runner->>Store: fetch template
        Store-->>Runner: template
    end
    Runner->>Known: find package for device
    alt package is not known
        Runner->>Runner: refresh app list once
    end
    Runner->>Scrcpy: launch compiled options
    API-->>Apps: accepted or error
```

This sequence shows that persisting picker state and supplying the template for a particular launch are distinct operations.

## Validated and safe app launch

`RunApp` resolves the template first, then accepts only an app remembered for the requested device serial. On a miss it refreshes that device’s list once and raises `AppNotFoundError` if the package remains absent; no scrcpy launch occurs in that case ([RunApp](../../descpy-api/src/descpy_api/application/apps/run_app.py#L27-L39), [app use-case tests](../../descpy-api/tests/test_apps_use_cases.py#L122-L164)).

The template supplies the profile, but server-known `DeviceApp` data supplies the package and title. `StartAppDecorator` sets `start_app` and prefixes the package with `+` when `OnOpen.RESTART`; `app_options` also derives the title from the known app name, strips NUL characters, caps it at 200 characters, and falls back to the package ([app options](../../descpy-api/src/descpy_api/domain/apps/options.py#L12-L44)). The adapter further replaces command-interpreted characters in a title when scrcpy is a Windows batch file, so a phone-provided name cannot become a `cmd.exe` command ([scrcpy adapter](../../descpy-api/src/descpy_api/infrastructure/scrcpy/adapter.py#L238-L247)).

## What a response means

`POST /apps/run` returns `202 Accepted` only after `RunApp.execute` completes, and its route explicitly defines that as “started, not running” ([apps router](../../descpy-api/src/descpy_api/api/routers/apps.py#L62-L84)). The normal adapter `launch()` starts scrcpy and returns without waiting for the process to exit ([scrcpy adapter](../../descpy-api/src/descpy_api/infrastructure/scrcpy/adapter.py#L111-L136), [launch helper](../../descpy-api/src/descpy_api/infrastructure/scrcpy/adapter.py#L222-L235)).

Camera is the exception: `launch_watched()` waits for `WATCH_SECONDS` (10 seconds) and turns a nonzero early exit into `ToolExecutionError` ([scrcpy adapter](../../descpy-api/src/descpy_api/infrastructure/scrcpy/adapter.py#L35-L42), [watched launch](../../descpy-api/src/descpy_api/infrastructure/scrcpy/adapter.py#L172-L188)). That still establishes only that no observed early failure was reported, not a durable usable window.

## Safe changes

Add a Mirror, Dex, or Camera option by carrying a typed value through its settings-to-profiler conversion. Add an app-window option through `TemplateSettings` and its Flutter template draft, while preserving the boundary between a persisted picker selection and the template ID explicitly supplied to `RunApp`. Keep package and title derivation after device-specific known-app validation. For related process behavior, see [scrcpy processes](../integrations/scrcpy-processes.md); for shared sound behavior, see [Phone audio](phone-audio.md).
