---
type: architecture
title: Flutter app architecture
description: The Flutter client’s layer boundaries, dependency construction, mode lifecycle, sidecar failure boundary, and Apps/Templates coordination.
tags: [flutter, bloc, riverpod, architecture, sidecar]
verified:
  - by: openwiki/0.11.0
    at: 2026-12-28T18:08:56.856Z
sources:
  - id: openwiki-source-c3934473eb812c1f91b7a5b8
    resource: repo://descpy-app/lib/app_blocs.dart
  - id: openwiki-source-6a9c971a2a6be230cbba48b1
    resource: repo://descpy-app/lib/app.dart
  - id: openwiki-source-b4a5c7c23a3d61cddcec47ab
    resource: repo://descpy-app/lib/core/data/sidecar_client.dart
  - id: openwiki-source-2de407c5c7578d4f80edf9d1
    resource: repo://descpy-app/lib/core/domain/health_state.dart
  - id: openwiki-source-205ac886e88eb6514f91c19d
    resource: repo://descpy-app/lib/core/domain/run_target.dart
  - id: openwiki-source-067f3687a88a1fefdfe22d23
    resource: repo://descpy-app/lib/core/ui/app_button.dart
  - id: openwiki-source-14b255c9b628cf7e485b8c17
    resource: repo://descpy-app/lib/core/ui/click_of_any_length.dart
  - id: openwiki-source-b4ab117cf3fcd93204d7f37c
    resource: repo://descpy-app/lib/di/dependencies.dart
  - id: openwiki-source-fd999b3f6b7d67fe819dfdd4
    resource: repo://descpy-app/lib/features/apps/presentation/bloc/apps_bloc.dart
  - id: openwiki-source-5c1c423c913e7d5e336a939a
    resource: repo://descpy-app/lib/features/apps/presentation/bloc/templates_bloc.dart
  - id: openwiki-source-c2ace1ca916aada02462e088
    resource: repo://descpy-app/lib/features/mirror/presentation/bloc/mirror_bloc.dart
  - id: openwiki-source-54d760c2c0dad089bd6d322a
    resource: repo://descpy-app/lib/main.dart
  - id: openwiki-source-a6c9a8dcff9cb32c8134f5fc
    resource: repo://descpy-app/test/features/apps/presentation/bloc/apps_bloc_test.dart
  - id: openwiki-source-bf12a88501414c4481c9b450
    resource: repo://descpy-app/test/features/apps/presentation/bloc/templates_bloc_test.dart
  - id: openwiki-source-2c716955c56efac0461e8e02
    resource: repo://descpy-app/test/support/architecture_rules.dart
generated: { by: "openwiki/0.11.0", at: "2026-12-28T18:08:56.856Z" }
---

# Flutter app architecture

`descpy-app` is the Flutter HTTP client for the [sidecar](sidecar.md). It composes independently owned features into one page rather than allowing features to depend on one another. The app does not host scrcpy or adb behavior directly; repositories communicate with the sidecar.

## Boundaries and construction

The project uses `domain`, `application`, `data`, and `presentation` directories under `core` and the features that need them. Domain code is the inward-facing model and repository boundary; application services coordinate domain-facing work; data implements HTTP and process-facing infrastructure; presentation contains widgets and Bloc/Cubit state.

Architecture tests enforce the important dependency directions:

- a feature cannot import another feature;
- a bloc cannot import another bloc or a widget;
- a widget talks to its bloc rather than an application service or repository; and
- Riverpod is restricted to wiring, where stateful provider types are prohibited.

`main.dart` initializes Flutter, installs the Bloc observer, asynchronously loads `AppConfig`, and overrides `appConfigProvider` for the root `ProviderScope`. The providers in `di/dependencies.dart` are constructors and lifetime owners: they assemble the HTTP client, repositories, optional owned sidecar, and health/device monitors, and close disposable resources when their provider scope is disposed. They are not screen state.

`AppBlocs` is the bridge from that construction graph to presentation state. It reads Riverpod dependencies and creates page-lifetime Blocs. `HealthBloc` and `DevicesBloc` are eager and receive their start events immediately. The health monitor depends on `sidecarProvider`, whose first use selects either an external sidecar or starts the configured owned sidecar. Mode-specific Blocs are lazy `BlocProvider`s: Flutter creates one when a descendant first reads it, and it remains available until the page is disposed.

```mermaid
flowchart LR
  Config["AppConfig"] --> Providers["Riverpod construction providers"]
  Providers --> Monitor["Health and device monitors"]
  Providers --> Repos["HTTP repositories"]
  Monitor --> CoreBlocs["HealthBloc and DevicesBloc"]
  Repos --> FeatureBlocs["Mode feature blocs"]
  CoreBlocs --> App["App mode UI"]
  FeatureBlocs --> App
```

This shows the construction boundary: Riverpod supplies infrastructure, while Blocs own observable presentation state.

## Mode lifecycle and shared monitor state

`DescpyApp` joins the feature sections in `app.dart`, which is the permitted composition point. `_ModeOpener` observes both the selected `AppMode` and `HealthBloc`. It treats the active mode as absent when `isServiceDown` is true, closes the previously open mode before opening the next one, and does nothing when the effective mode did not change. Mirror, Dex, and Camera each receive their respective opened/closed event. Apps mode opens and closes **both** `AppsBloc` and `TemplatesBloc`.

Feature Blocs do not call each other. They follow the shared health/device monitor state through `watchRunTarget`; this lets an asynchronous request be invalidated by a changed device or an unavailable sidecar without a cross-feature dependency. Mirror follows the same concurrency discipline: a newer settings load cancels the older handler, while an in-progress launch ignores further clicks and rejects an obsolete result. `isHealthy` describes the last health result and can remain true while an owned sidecar is restarting. `canMirror` is stricter: it also requires the sidecar to be running, so it is appropriate for enabling actions. A `RunTarget` is empty when the service is unhealthy because the device list is stale.

```mermaid
flowchart LR
  Sidecar["Sidecar lifecycle"] --> Health["HealthMonitor"]
  HealthEndpoint["Health endpoint"] --> Health
  DeviceEvents["Device events"] --> Devices["DeviceMonitor"]
  Health --> Target["RunTarget"]
  Devices --> Target
  Target --> Apps["AppsBloc"]
  Health --> Templates["TemplatesBloc"]
  Mode["AppMode and health state"] --> Opener["Mode opener"]
  Opener --> Apps
  Opener --> Templates
```

This is the current Apps-mode wiring: Apps follows the run target, Templates follows health readiness, and the mode opener controls both lifecycles.

## Sidecar request failure boundary

`SidecarClient` is the common HTTP boundary used by repositories. Its default request timeout is 10 seconds. A client connection failure or timeout becomes `SidecarUnreachableException`; a non-2xx response becomes `SidecarResponseException`, preserving a string `detail` when supplied by the API; and a `FormatException` from a response parser becomes the fixed unexpected-response exception. This gives blocs a common `SidecarException` category for recoverable service failures while allowing unexpected programming errors to be reported separately.

## Apps and Templates: coordinated, separate state

Apps mode deliberately uses two Blocs because the two concerns have different readiness inputs and mutations:

- `AppsBloc` owns the app list, shown device, icons, opening state, and launch failure. When Apps opens it begins following `RunTarget`; a target or device change clears transient launch/icon state, renews the icon cache, and requests the applicable device’s app list. It fetches apps only when an openable target and shown device exist.
- `TemplatesBloc` owns the template list, selected template, and editor draft. It loads only while Apps is open and health reports `canMirror`; reopening Apps or a restored ready state triggers a refresh. Its monitor subscription remains installed after the first opening, but it does not load while the mode is closed.

Both blocs make loads restartable and reject stale responses. `AppsBloc` additionally checks that the request’s device is still shown and that opening is still allowed before applying a list or failure; it only asks the health monitor to check after a current `SidecarException`. A failed list leaves its last successful list visible, and the health check does **not** automatically start another list request: a later refresh, applicable target change, or reopening Apps is the retry path. An app launch is not cancelled by a second click: the bloc refuses a launch already marked as opening, maintains a minimum three-second opening indication, and discards its eventual result if a target change invalidated the launch generation.

Templates protects a different set of races. A refresh repeats if a template change occurred during its fetch, so it does not overwrite local mutations. Picking takes effect optimistically and serializes persistence so that rapid picks are saved in order and the last pick is persisted last; a failed pick remains visibly selected until a later successful pick or a reload proves its template is gone. Save and delete remember the editor generation, so an answer after that editor has closed cannot alter a subsequently opened editor. Failed save or delete operations retain the draft/editor failure state, request a health check for sidecar failures, and refresh because the server-side mutation may have succeeded even though its response was lost.

The template Bloc’s behavior is exercised directly in [its Bloc tests](../../descpy-app/test/features/apps/presentation/bloc/templates_bloc_test.dart); the architecture rules themselves are tested by [the architecture test](../../descpy-app/test/architecture_test.dart). See [Testing and CI](../operations/testing.md) for the broader test workflow.

## UI boundary

Presentation styling is supplied through the app theme and shared UI components rather than being a concern of feature Blocs. Use `AppButton` rather than `RemixButton` directly: the pinned `naked_ui` 2.0.0-rc.4 treats a press held for at least half a second as a long press and otherwise ignores it; `ClickOfAnyLength` supplies the matching long-press callback so releasing inside the control still invokes `onPressed`.

## Safely changing the app layer

When adding a mode or capability, keep the dependency direction intact: define domain contracts first, implement them in data, use application services for reusable coordination, and put interaction state in a Bloc. Add construction providers in `di/dependencies.dart`, the page-lifetime Bloc in `app_blocs.dart`, and feature composition/mode lifecycle cases in `app.dart`. If a feature must react to service or device changes, consume the monitor-derived state rather than importing another feature’s Bloc.

Related: [App and sidecar lifecycle](../workflows/app-and-sidecar-lifecycle.md), [Launching sessions](../workflows/launching-sessions.md), [Storage](../concepts/storage.md), and [Quickstart](../quickstart.md).
