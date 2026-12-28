---
type: architecture
title: Flutter app architecture
description: Clean-layer boundaries and page-lifetime Bloc coordination in the Flutter client, including Riverpod construction, monitor-derived readiness, mode lifecycles, and sidecar failure handling.
tags: [flutter, bloc, riverpod, clean-architecture, sidecar]
verified:
  - by: openwiki/0.11.0
    at: 2026-12-28T18:33:44.769Z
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
  - id: openwiki-source-25cde7b8e5a43e3d18440375
    resource: repo://descpy-app/lib/features/audio/presentation/bloc/audio_bloc.dart
  - id: openwiki-source-c2ace1ca916aada02462e088
    resource: repo://descpy-app/lib/features/mirror/presentation/bloc/mirror_bloc.dart
  - id: openwiki-source-54d760c2c0dad089bd6d322a
    resource: repo://descpy-app/lib/main.dart
  - id: openwiki-source-a6c9a8dcff9cb32c8134f5fc
    resource: repo://descpy-app/test/features/apps/presentation/bloc/apps_bloc_test.dart
  - id: openwiki-source-bf12a88501414c4481c9b450
    resource: repo://descpy-app/test/features/apps/presentation/bloc/templates_bloc_test.dart
  - id: openwiki-source-e941014acd9a93664cc985de
    resource: repo://descpy-app/test/features/audio/presentation/bloc/audio_bloc_test.dart
  - id: openwiki-source-2c716955c56efac0461e8e02
    resource: repo://descpy-app/test/support/architecture_rules.dart
generated: { by: "openwiki/0.11.0", at: "2026-12-28T18:33:44.769Z" }
---

# Flutter app architecture

`descpy-app` is the Flutter client for the [sidecar](sidecar.md). It composes independent features into one page; it does not implement scrcpy or adb behavior itself. Repositories are the client boundary to the sidecar.

## Boundaries: clean layers, feature isolation, and UI state

The app uses `domain`, `application`, `data`, and `presentation` directories under `core` and under features where needed. Domain code contains models, rules, repository interfaces, and `SidecarException`; application services coordinate shared domain-facing behavior; data implements HTTP and process-facing infrastructure; presentation contains widgets and Bloc/Cubit state. `main.dart`, `app_blocs.dart`, `app.dart`, and `di/` are the wiring/composition edge.

Automated architecture rules enforce the important boundaries:

- features do not import one another; `app.dart` is the composition point;
- a Bloc imports neither another Bloc nor a widget;
- widgets talk to Blocs, not repositories or application services; and
- Riverpod is limited to wiring, where stateful provider types are forbidden.

This makes a feature react to shared conditions through core services rather than through another feature’s presentation state. The [architecture test](../../descpy-app/test/architecture_test.dart) runs those rules; update its rule definitions with this architecture if a boundary genuinely changes.

## Construction: Riverpod creates dependencies; Blocs hold page state

`main` loads `AppConfig`, overrides `appConfigProvider` in the root `ProviderScope`, and installs the Bloc observer. The providers in `di/dependencies.dart` construct and dispose the HTTP client, typed repositories, optional owned sidecar, and monitors. They are construction and resource-lifetime wiring, not screen state.

`AppBlocs` reads those providers and creates the page-lifetime Blocs. `HealthBloc` and `DevicesBloc` are eager and immediately receive their start events. Creating `HealthBloc` reads the health monitor, which reads `sidecarProvider`; if configuration specifies an owned sidecar, that first use creates it. The mode Blocs—including `AudioBloc`, `AppsBloc`, and `TemplatesBloc`—use the default lazy `BlocProvider` behavior: they are constructed on first descendant lookup and then remain available until the page is disposed.

```mermaid
flowchart LR
  Config["AppConfig"] --> Scope["ProviderScope"]
  Scope --> Providers["Riverpod providers"]
  Providers --> Client["SidecarClient"]
  Client --> Repositories["HTTP repositories"]
  Providers --> Sidecar["External or owned sidecar"]
  Sidecar --> HealthMonitor["HealthMonitor"]
  Repositories --> HealthMonitor
  Repositories --> DeviceMonitor["DeviceMonitor"]
  HealthMonitor --> CoreBlocs["HealthBloc and DevicesBloc"]
  DeviceMonitor --> CoreBlocs
  Repositories --> ModeBlocs["Page-lifetime mode Blocs"]
  HealthMonitor --> ModeBlocs
  DeviceMonitor --> ModeBlocs
```

This construction graph separates Riverpod-owned infrastructure from Bloc-owned observable presentation state.

## Monitor-derived readiness and mode lifecycle

Blocs do not directly coordinate with other Blocs. Shared `HealthMonitor` and `DeviceMonitor` state is joined by `watchRunTarget`; a changed device or sidecar readiness can therefore invalidate a feature operation without a cross-feature import. `isHealthy` represents the last health result and can stay true while an owned sidecar is restarting. `canMirror` is stricter because it also requires the sidecar to be running, and is the readiness check for actions. A `RunTarget` is empty while descpy is unhealthy because device information is then stale.

`_ModeOpener` observes the selected `AppMode` and `HealthBloc`. When the service is down, its effective mode is `null`; otherwise it is the selected mode. On a change, it closes the previous effective mode before opening the next. It dispatches matching opened/closed events for Mirror, Dex, Camera, Apps, and Audio. Apps dispatches to both `AppsBloc` and `TemplatesBloc`, whereas Audio dispatches to `AudioBloc`.

```mermaid
flowchart TD
  Selection["AppModeCubit selection"] --> Opener["Mode opener"]
  HealthState["HealthBloc state"] --> Down{"Service down"}
  Down -->|yes| NoMode["Effective mode is none"]
  Down -->|no| Opener
  Opener --> Changed{"Effective mode changed"}
  NoMode --> Changed
  Changed -->|yes| Close["Close prior mode"]
  Close --> Open["Open next mode"]
  Open --> Apps["AppsBloc and TemplatesBloc"]
  Open --> Audio["AudioBloc"]
  Open --> Other["Mirror Dex or Camera Bloc"]
  Changed -->|no| Keep["Keep current lifecycle"]
  HealthState --> Target["RunTarget"]
  DeviceMonitor["DeviceMonitor"] --> Target
  Target --> Apps
  Target --> Audio
```

This shows that mode visibility/lifecycle and monitor-derived operating readiness are related but separate inputs.

## Apps and Templates: coordinated in the UI, separate state

Apps mode deliberately has two Blocs with different inputs and mutation rules. `AppsBloc` follows `RunTarget` while Apps is open. A target or shown-device change renews the icon cache, clears transient launch/icon state, and requests a list only when the target permits opening and a shown device exists. List refresh is restartable, and device/availability checks discard an obsolete result. A sidecar failure triggers a health check but does not itself retry the app-list request; a later refresh, target change, or mode opening does.

`TemplatesBloc` is separately opened and closed with Apps. It refreshes only when Apps is open and health says `canMirror`; after its first opening it continues observing health, but does not load while closed. Its refresh is restartable and repeats if a concurrent template change would make the received list stale. Template selection is optimistic and serialized so rapid selections persist in order. Save/delete tracks editor generations so a response after an editor closes or changes cannot alter a later editor; failures retain the relevant editor failure state, request a health check for sidecar failures, and schedule a refresh because a server mutation may have succeeded despite a lost response.

The UI is the permitted coordinator: it can supply the template selected by `TemplatesBloc` to an `AppOpenRequested` event and can react to a launch failure. Neither feature Bloc imports the other.

## Audio: sidecar-owned sound, mode-scoped visibility

Audio is also a page-lifetime mode Bloc, but it is not another Apps/Templates concern. The sidecar owns phone sound: closing Audio stops the Bloc’s sound stream and clears the visible sound state, but does **not** issue a stop request, so sound can continue while the Audio mode is hidden.

When Audio is open, `AudioBloc` follows `RunTarget` and subscribes to the selected device’s sound stream only while it has a healthy target. It retains the last device when that phone disappears, so it can continue following and show the reported end reason; it does not start sound again merely because the device reappears. Stream interruptions retain the last known sound, request one health check per interruption, and reconnect after one second. A start or stop failure adds an error and requests a health check without replacing the sidecar-reported sound state. Starts and stops are sequenced so a stop waits for an outstanding start on the same phone, preventing a stop from overtaking a start and leaving sound on.

[Audio Bloc tests](../../descpy-app/test/features/audio/presentation/bloc/audio_bloc_test.dart) cover mode close/reopen, stream reconnection, device disappearance, failure display, and start/stop ordering.

## Sidecar request-failure boundary

`SidecarClient` is the common HTTP boundary used by repositories. Its default timeout is 10 seconds. HTTP-client connection failures and timeouts become `SidecarUnreachableException`; a non-2xx response becomes `SidecarResponseException`, carrying API `detail` text when available; and a `FormatException` produced by a response parser becomes the fixed unexpected-response exception. Consequently, Blocs can treat `SidecarException` as a recoverable service failure while reporting unexpected errors through `addError`.

## Safe changes

When adding a capability, retain the direction of dependency: introduce domain contracts and rules, implement the HTTP/data boundary, add an application service only for genuinely shared coordination, and keep interaction state in a Bloc. Add dependency providers in `di/dependencies.dart`, the page-lifetime Bloc in `app_blocs.dart`, and mode lifecycle cases in `app.dart` when it is a mode. Consume monitor-derived state rather than importing another feature’s Bloc.

Related: [App and sidecar lifecycle](../workflows/app-and-sidecar-lifecycle.md), [Device tracking](../workflows/device-tracking.md), [Launching sessions](../workflows/launching-sessions.md), [Phone audio](../workflows/phone-audio.md), and [Testing](../operations/testing.md).
