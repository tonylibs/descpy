# Design

## Context

See `proposal.md` for the motivation and `specs/app-architecture/spec.md` for the requirements. This describes the app as of `5edcb0f`, with the launcher icons.

- **State today**: plain values (`appModeProvider`, drafts, filter), loads (`mirrorSettingsProvider`, `deviceAppsProvider`), a stream (`devicesProvider`), launches (`mirrorLaunchProvider`) and values derived from all of them (`targetDeviceProvider`, `appsBlockedReasonProvider`). `autoDispose` decides when something is loaded again or reset, so leaving a mode or becoming unhealthy resets state only because nobody watches it any more.
- **Sidecar access today**: `SidecarApi` has every call of every feature, and `HttpSidecarApi` implements it in more than 400 lines. The settings models have `fromJson`, `toRunJson`, `apiValue` and `label`.
- **Tests**: 398 tests pass. Widget tests replace `sidecarApiProvider` through `pump_app.dart`, so most of them don't depend on how state is held.
- **Packages**: `flutter_bloc` 9.1.4, `bloc_concurrency` 0.3.2 and `equatable` 3.0.0 resolve next to `flutter_riverpod` 3.5.0 with Flutter 3.50.3. The 392 tests of `eb8a1e9` still passed with them added.
- **ADRs**: ADR-0006 gives the sidecar its layers, and this design follows its idea. ADR-0001 (the sidecar owns sessions and app data), ADR-0004 (Mix and Remix), ADR-0005 (event streams), ADR-0009 (dedicated features) and ADR-0012 (job object) constrain the app, and it keeps to them.

## Goals / Non-Goals

**Goals:**

- One place per feature that lists what can happen (events) and what is shown (state).
- Explicit rules for when state is loaded, kept and reset, testable without widgets and HTTP.
- The same layers in the app and the sidecar.

**Non-Goals:**

- A use case class for every action (decision 2).
- A shared generic feature bloc for Mirror, Dex and Camera (ADR-0009).
- Separate Dart packages per layer.

## Decisions

### 1. Features first, then layers

```
presentation  ──►  application  ──►  domain  ◄──  data
blocs, widgets     shared rules      entities,     HTTP, JSON,
                                     interfaces    processes
```

```
lib/
  main.dart
  app.dart, app_mode.dart, app_blocs.dart     the page, and where blocs are created
  di/dependencies.dart                        all Riverpod providers
  core/
    domain/         Device, HealthReport, HealthState, DevicesState, RunTarget, WindowMode,
                    SidecarState, SidecarException; HealthRepository, DevicesRepository, Sidecar
    application/    CurrentValue, HealthMonitor, DeviceMonitor, watchRunTarget
    data/           SidecarClient, HttpHealthRepository, HttpDevicesRepository, AppConfig,
                    sidecar/ (SidecarProcess, SidecarLog, OwnSidecar, ExternalSidecar)
    presentation/   HealthBloc, DevicesBloc, LaunchStatus, AppBlocObserver
    ui/             as today (ADR-0004), counts as presentation
  features/mirror/
    domain/         MirrorSettings, MirrorDraft, DeviceDisplay, MirrorRepository
    data/           HttpMirrorRepository, with the JSON of its entities
    presentation/   bloc/, labels, widgets
```

Dex, Camera and Apps look like Mirror. Health and Devices keep only `presentation/`, because their rules are shared and so in `core/`. A layer with nothing in it has no folder.

`di/` and the files directly in `lib/` are the composition root, the counterpart of `main.py` and `deps.py`, and the only code that knows every layer. The providers can't be in `core/`, because `core/` must not import features.

*Alternative*: layers first (`lib/domain/mirror/`), as in the sidecar. The app already has feature folders that must not import each other, and one feature would be spread over three trees.

### 2. An application service or use case only where there is a rule

The application layer holds what combines several repositories or outlives one bloc:

- `HealthMonitor(HealthRepository, Sidecar)` decides when health is checked and what counts as ready.
- `DeviceMonitor(DevicesRepository)` follows the devices, reconnects, and keeps the selection.
- `watchRunTarget(HealthMonitor, DeviceMonitor)` says where something can run.

For its own settings and launches, a feature bloc calls its repository interface directly. A `RunMirror` use case would only forward one call: the sidecar already validates and saves the settings (ADR-0001). The one shared step, checking health after a failure, has to stay in the bloc, because only the bloc knows whether the result is outdated.

Rules about a single entity belong to the domain, such as applying a draft to saved settings, falling back to the main screen, filtering apps, and needing Android 12 for the camera.

*Alternative*: one class per action, as in the sidecar. That is about nine classes that forward a call. One can be added when a rule appears.

### 3. Each feature has its own repository on a small HTTP client

`HttpSidecarApi` is split:

- `SidecarClient` in `core/data/` sends requests and maps every failure to a `SidecarException`, with today's messages and time limits as parameters.
- `MirrorRepository` has `fetchMirrorSettings`, `fetchDeviceDisplays` and `runMirror`. `HttpMirrorRepository` implements them, and owns the JSON. The others are split in the same way, and long time limits move to the feature that needs them.
- The event stream moves to `HttpDevicesRepository` unchanged.

`SidecarException` keeps its name and is part of the domain, because blocs show its message. The methods keep the names they have in `SidecarApi`. So `FakeSidecarApi` only changes its `implements` clause to all repository interfaces, and one function in `test/support/` replaces all repository providers with it. The widget tests keep one fake for the whole sidecar.

Labels become extensions in the presentation layer, such as `MirrorQualityLabel`, so widgets still write `quality.label`.

*Alternative*: keep `SidecarApi` and put repositories in front of it. They would only forward calls, and `core/` would still have to know the entities of every feature.

### 4. Bloc for overlapping work, Cubit for plain choices

| Holder | Kind | Why |
|---|---|---|
| `HealthBloc`, `DevicesBloc` | Bloc | Follow streams, and retry or refresh on request |
| `MirrorBloc`, `DexBloc`, `CameraBloc`, `AppsBloc` | Bloc | Loads and launches overlap with changes of device and readiness |
| `AppModeCubit`, `AppFilterCubit` | Cubit | One synchronous setter each |

The project owner chose this mix. Only events would add classes for two setters, and only cubits would keep the stale-result checks that this change wants to make explicit. A cubit throws when it emits after it was closed, so cubits here do no asynchronous work.

All blocs live as long as the page and are created in `app_blocs.dart`. The feature blocs are lazy, so a mode that is never opened creates nothing.

### 5. Riverpod only injects dependencies

`di/dependencies.dart` holds plain `Provider`s for the configuration, `SidecarClient`, `Sidecar`, the six repositories and the two monitors. Each disposes what it creates with `ref.onDispose`. `app_blocs.dart` is the only widget that reads them, and passes them to constructors:

```dart
BlocProvider(
  create: (_) => MirrorBloc(
    repository: ref.read(mirrorRepositoryProvider),
    health: ref.read(healthMonitorProvider),
    devices: ref.read(deviceMonitorProvider),
  ),
),
```

`main.dart` still overrides `appConfigProvider`. Overriding one dependency replaces it in everything that is made from it, which passing objects by hand doesn't give.

*Alternative*: `RepositoryProvider` from `flutter_bloc`. It needs no second library. The project owner prefers Riverpod, which also has no lookup by `BuildContext` that can fail at run time, and which the tests already use. The cost is two libraries that could both hold state, which the check in decision 10 prevents.

### 6. Shared state comes from application services

`CurrentValue<T>` gives a new listener the current value and then every change. It uses `Stream.multi`, so that nothing is lost between the two. That is about 20 lines, so `rxdart` isn't needed.

**`HealthMonitor`** holds the sidecar's state together with the last check, because readiness depends on both:

- `HealthState` has `sidecar`, `report`, `error`, `isChecking` and `isFirstCheck`, and derives `isHealthy` and `canMirror` with today's meaning.
- It checks once whenever the sidecar starts running, and `check()` checks again. Only the newest check counts.
- A check that the user asked for keeps the last error until it has finished. A new start of the sidecar clears the error, because it is outdated.
- `report` stays during a restart, so that the page keeps its content. It is dropped when a check fails.
- While the sidecar starts or restarts, `isChecking` stays true and nothing is requested. When it has failed, the error is `SidecarUnreachableException`.

**`DeviceMonitor`** takes over `_DeviceFollower` with its reconnecting unchanged, and adds the selection, because the target device depends on both. `follow()` starts, `refresh()` starts over and keeps the shown list, and `stop()` forgets everything. `DevicesState` derives `ready`, `selected` and `target`. `Device` gets value equality, so that an unchanged list doesn't rebuild the page.

**`DevicesBloc`** connects the two monitors: it follows devices while `isHealthy` is true, stops otherwise, and asks for one health check per series of failures.

**`RunTarget`** is a value made from both states: whether descpy is ready, the target device, and whether a ready device has to be selected first. `watchRunTarget` streams it without repeats. Every feature bloc subscribes to it instead of combining two streams itself.

### 7. Modes are opened and closed by events

`app.dart` listens to `AppModeCubit` and sends the bloc of the old mode a `…Closed` event and the bloc of the new one an `…Opened` event. The first mode is opened when the page starts, and the shown one is closed when the page is replaced because the service is down. This replaces `autoDispose`:

| Moment | Feature bloc |
|---|---|
| Opened and healthy, or healthy again while open | Loads the saved settings |
| Closed or unhealthy | Drops saved settings, displays and launch status |
| Target device or `canMirror` changes | Resets the launch status. Mirror loads the displays of the new device |
| Service restarts, still healthy | Keeps the settings |
| Always | Keeps the user's edits. `AppsBloc` also keeps the last list of each device |

*Alternative*: create a mode's bloc when the mode is shown, with a `BlocProvider` around the page. Changing the provider's type rebuilds everything below it, including the mode cards and the device list, so the keyboard focus would be lost on every change of mode.

### 8. Two ways to drop outdated results

- **Loads** (settings, displays, app list): one event both loads and clears, depending on the target device and readiness at that moment, with `restartable()` from `bloc_concurrency`. A newer event cancels the older handler, whose `emit` then does nothing. After each `await`, a handler returns if `emit.isDone`, before it asks for a health check.
- **Launches**: they can't use `restartable()`, because a second click must not cancel a running launch, nor `droppable()`, because a launch on the previous device must not block one on the new device. The handler ignores the event while a launch is in progress. Every start and every reset increases an attempt number in the bloc, and a result with an older number is dropped.

Each handler keeps the loading logic of today, including `minOpeningTime` for apps.

**Launcher icons** follow the same rules with a different means. `AppIconCache` keeps its batches and limits, moves to the application layer of Apps, and takes an `AppsRepository`. `AppsBloc` owns one cache for the shown list:

- A tile sends an event when it is built and may load its icon, so only tiles near the visible area ask, as today. It selects its own icon from the state, which holds no more icons than the cache. The events of one frame arrive one by one, so the cache starts a batch with a timer instead of a microtask, which would run after the first of them.
- Every successful refresh replaces the cache, also when the new list equals the old one. Today that follows from `savedAppsProvider` holding a new list object. A bloc drops an equal state, so the handler has to do it explicitly.
- Closing the mode, losing readiness and changing the device dispose the cache, and a late icon is then dropped.
- A missing icon stays a letter and is never an error.

### 9. Entities and states are immutable values

Entities and states extend `Equatable`. A bloc drops a state that equals the last one, and widgets rebuild less with `context.select` and `BlocSelector`. It replaces the handwritten equality of the models, and `@immutable` from Flutter, which the domain must not import.

`LaunchStatus` is a sealed class with `LaunchRunning`, `LaunchSucceeded` and `LaunchFailed(message)`, or null before a launch. Settings and displays use an enum for their loading state next to the value, because a failed reload has to keep the previous list.

A handler catches every error. A `SidecarException` gives its message, anything else the text used today, and is also passed to `addError`. `AppBlocObserver`, installed in `main.dart`, logs those.

### 10. The boundaries are tested

`test/architecture_test.dart` reads the imports of every file in `lib/`, and fails with the file and the import for:

- an import that points outward: domain to any other layer, to Flutter, `dart:io` or `http`; application to data or presentation; data and presentation to each other
- a feature that imports another feature, or `core/` that imports a feature
- a bloc or cubit that imports another one or a widget, and a widget that imports a repository or an application service
- Riverpod outside `di/`, `app_blocs.dart` and `main.dart`, and any notifier, future or stream provider

The rules are functions that take a path and source text, so the test also runs them on invalid examples.

*Alternative*: `bloc_lint`. It covers some of these rules, but it runs through a separate globally installed tool, and it doesn't know the app's own layers.

### 11. Tests use the existing fakes

Service and bloc tests use `flutter_test`, `fake_async` and `FakeSidecarApi`, as the provider tests do. `bloc_test` would add a mocking library that the project avoids, and most cases need control over time.

`FakeSidecarNotifier` becomes `FakeSidecar`, which implements `Sidecar`. The API tests keep their HTTP fakes and expectations, and so show that the JSON hasn't changed.

## Risks / Trade-offs

- [Behavior that `autoDispose` provided by accident gets lost] → The table in decision 7 states it, widget tests keep their expectations, and the tests that the old structure needed are ported before the old code is deleted. Tests for returning to a mode, the kept focus and a restart are added where they are missing.
- [A field is lost or renamed when JSON moves out of the models] → The API tests move first and keep their exact expected bodies.
- [Events are handled a moment later than today's direct calls] → Handlers check the state again when they run, so two quick clicks still start one launch. Tests send events and then let time pass.
- [Health and devices reach a bloc in separate steps] → `RunTarget` is made from the current value of both, so it never mixes an old and a new one. Being not ready always wins.
- [Riverpod starts to hold state again] → The check fails on any provider other than a plain one.
- [More files and classes per feature] → Accepted, and limited by decision 2. Edits to settings use one event with a partial draft, not one event per field.
- [A large pull request in which moved files hide changes] → Moves and changes of behavior are in separate commits, each with passing tests, so that Git shows moves as such.

## Migration Plan

Riverpod can hold both dependencies and the remaining state during the work, so each step below can end with passing tests:

1. Packages, and the architecture check without the rules that the old code breaks.
2. Layers without a change of state: split the API client, move entities, JSON and labels, and move the providers of dependencies to `di/`. The old state providers stay and use the new repositories.
3. Health, sidecar and devices: monitors and their blocs. Until step 5, thin temporary providers expose the monitors to features that haven't moved.
4. Mirror, Dex, Camera and Apps, one at a time.
5. The mode and the page. Delete the old providers and the temporary ones, and enable every rule.
6. Documentation, then a run with a real device and one without.

It lands as one pull request, so `main` never has two ways to hold state. Nothing is stored and no API changes, so reverting the pull request is a complete rollback.

## Open Questions

None. No accepted ADR has to be revisited. ADR-0016 records the layers, blocs and the limited role of Riverpod, and the project owner accepted it on 2026-12-23. The number 0015 is used by tonylibs/descpy#32.
