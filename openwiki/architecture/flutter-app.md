---
type: architecture
title: Flutter app architecture
description: How descpy-app is layered around blocs, how shared monitors feed every feature, how outdated results are dropped, and which UI conventions apply.
tags: [flutter, bloc, riverpod, architecture, ui]
verified:
  - by: openwiki/0.11.0
    at: 2026-12-28T07:31:24.357Z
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
  - id: openwiki-source-c2ace1ca916aada02462e088
    resource: repo://descpy-app/lib/features/mirror/presentation/bloc/mirror_bloc.dart
  - id: openwiki-source-2c716955c56efac0461e8e02
    resource: repo://descpy-app/test/support/architecture_rules.dart
generated: { by: "claude-code", at: "2026-12-28T07:31:24.357Z" }
---

# Flutter app architecture

`descpy-app` (Dart package `descpy_app`) is one page with four modes: Mirror, Dex, Camera and Apps. It is an HTTP client of the [sidecar](sidecar.md) and never runs scrcpy or adb itself. The hand-written guide is `descpy-app/ARCHITECTURE.md`; the reasons are in ADR-0016.

## Layers

`lib/core/` and each `lib/features/<name>/` contain the layers they need:

| Layer | Holds |
|---|---|
| `domain/` | Entities, repository interfaces, `SidecarException`. Pure Dart and `equatable` only |
| `application/` | Services shared by blocs, such as `HealthMonitor`, `DeviceMonitor`, `AppIconCache` |
| `data/` | HTTP repositories, JSON, configuration, the app's own sidecar process |
| `presentation/`, `core/ui/` | Blocs, widgets, labels, design tokens |
| Wiring | `main.dart`, `app_blocs.dart`, `di/` |

`test/architecture_test.dart` applies the rules in `test/support/architecture_rules.dart`. Besides inward imports, they forbid:

- one feature importing another; `app.dart` joins them instead
- a bloc importing another bloc or a widget (files ending in `_status.dart` are the shared exception)
- a widget importing an application service or a repository
- Riverpod outside the wiring, and Riverpod providers that hold state

If a rule must change, change the rules file and `ARCHITECTURE.md` together.

## Composition

`main` loads `AppConfig`, overrides `appConfigProvider` with it and runs `DescpyApp`. `di/dependencies.dart` builds the HTTP client, repositories, sidecar and monitors as plain `Provider`s. `AppBlocs` hands them to bloc constructors.

`HealthBloc` and `DevicesBloc` are created at once, because reading the health monitor also starts the app's own sidecar. Feature blocs are created when their mode is first opened, then live as long as the page so that edits survive a change of mode.

`_ModeOpener` in `app.dart` sends the current mode's bloc an `...Opened` event when the user sees it and `...Closed` when they leave. The page also counts as closed while the service is down, since another view replaces it.

## Shared state

Blocs do not talk to each other. They listen to services that expose a `CurrentValue`: each listener gets the current value first and then every change.

```mermaid
flowchart LR
  Sidecar[Sidecar state] --> HM[HealthMonitor]
  Health[GET /health] --> HM
  Events[GET /devices/events] --> DM[DeviceMonitor]
  HM --> RT[watchRunTarget]
  DM --> RT
  RT --> FB[Feature blocs]
```

`RunTarget` tells a feature whether something can run now and on which device. Two flags look alike but answer different questions:

- `isHealthy`: the last health check was good. It stays true while the app restarts its sidecar. Use it to decide **what to show**.
- `canMirror`: healthy and the sidecar is running. Use it to decide **whether an action is enabled**.

When nothing is healthy, `RunTarget` is empty, because the device list is then outdated. See [Live device tracking](../workflows/device-tracking.md) for the device half.

## Dropping outdated results

An answer can arrive after the user has switched device or mode. It must then change nothing.

- **Loads** use the `restartable()` transformer, so a newer event ends the older handler. Handlers check `emit.isDone` before side effects.
- **Launches** must not be cancelled by a second click. The handler ignores a click while one is running, and compares an attempt number when the answer arrives. The number also increases when the device or `canMirror` changes.

A current failure asks `HealthMonitor` for a check, since the service may have stopped. An outdated failure must not. `MirrorBloc` is the reference implementation; `test/support/settings_bloc_cases.dart` holds the cases shared by the three settings features.

User edits are kept as a draft whose null fields mean "unchanged". The draft is applied over the saved settings, so edits survive a reload.

## Talking to the sidecar

`SidecarClient` turns each failure into a `SidecarException`:

- no connection, or no answer in time: `SidecarUnreachableException`
- an error status: `SidecarResponseException` with the API's `detail`
- an answer that the parser rejects: a fixed "unexpected response" error

The default timeout is 10 seconds, longer than the sidecar's own limits for ordinary calls. Apps use 35 seconds and running Camera 30. When a sidecar limit changes, check the matching client timeout.

JSON is written by hand on both sides and no test compares them, so change the Dart and Pydantic models in the same pull request.

## UI conventions

- Styling uses Mix tokens from `core/ui/tokens.dart`; `AppTheme` supplies light and dark values. Features do not use raw colors.
- Use `AppButton` and `AppIconButton`, not the Remix buttons. The pinned `naked_ui` ignores a click held for half a second or longer, and `ClickOfAnyLength` works around that.
- `remix` and `naked_ui` are pinned to exact prereleases. Read their changelogs before updating.
- The page is built from slivers, so a long app grid builds only visible tiles.

## Adding a feature

1. Add entities and a repository interface in `domain/`.
2. Add JSON and an `Http...Repository` in `data/`.
3. Add the bloc in `presentation/bloc/`, following `watchRunTarget`.
4. Add widgets and label extensions in `presentation/`.
5. Add a provider in `di/dependencies.dart` and a `BlocProvider` in `app_blocs.dart`. A new mode also needs an `AppMode` value and its cases in `app.dart`.

Related: [App and sidecar lifecycle](../workflows/app-and-sidecar-lifecycle.md), [Launching sessions](../workflows/launching-sessions.md), [Testing and CI](../operations/testing.md).
