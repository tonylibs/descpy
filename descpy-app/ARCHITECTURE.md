# Architecture

The app follows Clean Architecture, with blocs in its presentation layer and Riverpod for dependency injection only. [ADR-0016](../docs/adr/0016-layer-the-app-around-blocs-and-inject-with-riverpod.md) says why.

```
lib/
  main.dart, app_blocs.dart, di/     Wiring: creates everything and passes it on
  app.dart, app_mode.dart            The page that joins the features
  core/                              Shared by features
    domain/ application/ data/ presentation/ ui/
  features/<name>/
    domain/ application/ data/ presentation/   Blocs are in presentation/bloc/
```

A folder exists only if it has something in it. Health and Devices have only `presentation/`, because their rules are shared and so in `core/`.

## Layers

| Layer | Holds | May import |
|---|---|---|
| `domain/` | Entities, rules about one entity, repository interfaces, `SidecarException` | Pure Dart and `equatable` |
| `application/` | Services that several blocs share or that outlive one event, such as `HealthMonitor`, `DeviceMonitor` and `AppIconCache` | The above and domain |
| `data/` | HTTP repositories, JSON, configuration, the app's own sidecar process | Domain, application, `http`, `dart:io` |
| `presentation/`, `core/ui/` | Blocs, widgets, labels and other texts | Domain, application, Flutter |
| Wiring | `main.dart`, `app_blocs.dart`, `di/` | Everything, and only it may import Riverpod |

Also:

- Features never import each other. `app.dart` joins them.
- A bloc knows no other bloc and no widget. It may import values that end in `_status.dart`, such as `LaunchStatus`.
- A widget talks to blocs only, never to a repository or an application service.

`test/architecture_test.dart` checks all of this and names the file that breaks a rule. If a rule has to change, change `test/support/architecture_rules.dart` and this page together.

There are no use case classes that only forward a call: a bloc calls a repository interface itself. Add an application service only for a rule that needs one.

## Add a feature

1. `domain/`: the entities, extending `Equatable`, and a repository interface. If the user can edit settings, a draft with `applyTo` and `merge`.
2. `data/`: the JSON and an `Http…Repository` on top of `SidecarClient`, and `watchSidecarEvents` for an event stream. It turns every failure into a `SidecarException`, also a malformed answer.
3. `presentation/bloc/`: the bloc with its events and state, as described below.
4. `presentation/`: the widgets, and the texts of domain enums as extensions in `<name>_labels.dart`.
5. Wiring: a repository provider in `di/dependencies.dart` and a `BlocProvider` in `app_blocs.dart`. For a new mode, also a value in `AppMode` and its cases in `app.dart`.

## Bloc, Cubit or service

- **Bloc**: anything that loads, launches or listens, because those overlap with a change of device or readiness.
- **Cubit**: one synchronous value, such as `AppModeCubit` and `AppFilterCubit`.
- **Application service**: state that several blocs need.
- **Widget state**: what only one widget needs, such as the search text of Apps.

States extend `Equatable`. A bloc drops a state that equals the last one, so an effect that must happen even then can't depend on a new state: `AppsState.iconVersion` changes with every loaded list for that reason. In widgets, select only what is shown with `context.select`, above all below a long list.

## Share state

Blocs don't talk to each other. They listen to the services in `core/application/`, which give each listener the current value and then every change (`CurrentValue`):

- `HealthMonitor` joins the state of the sidecar and the last health check. `isHealthy` decides what to show and stays true while the sidecar restarts. `canMirror` decides whether actions are possible.
- `DeviceMonitor` follows the devices, reconnects, and holds the selection. `DevicesBloc` tells it when to follow.
- `watchRunTarget` joins both to one `RunTarget`: whether something can run now, and on which device. Feature blocs listen to it only.

A feature can have several blocs, and those don't talk to each other either: the widget joins them. A click on an app takes the picked template from `TemplatesBloc` and gives it to `AppsBloc` in `AppOpenRequested`. When opening fails, a `BlocListener` asks `TemplatesBloc` to load again, because the template may be gone.

## Show a panel or a menu

- `AppDropdown` shows a choice and opens an `AppPopup` below it, `AppSelect` is one for a few plain values, and a menu at the pointer is an `AppPopup` with an `anchorKey`. Fill a popup with `PopupChoice` and other controls. The menus of naked_ui and Remix ignore a click on an item that is held for half a second or longer.
- `showSidePanel` and `confirm` in `core/ui/app_dialogs.dart` are pages above the one with the blocs. Pass a bloc on with `BlocProvider.value`. A panel therefore stays, with what the user entered, while the service is down.
- Keep what a panel edits in the bloc, and let only the bloc close it: the buttons and Escape send an event, and the panel pops when the editor is gone from the state.

## Open and close a mode

All blocs live as long as the page, so that edits stay. `app.dart` sends the bloc of a mode an `…Opened` event when the user sees it and a `…Closed` event when they leave, also when the page is replaced because the service is down.

| Moment | What a feature bloc does |
|---|---|
| Opened while healthy, or healthy again while open | Loads |
| Closed or unhealthy | Drops what it loaded, and the status of the last launch |
| Other device, or `canMirror` changes | Forgets the last launch. Mirror loads the displays and Apps the list of the new device |
| The service restarts | Keeps the settings |
| Always | Keeps the user's edits, and Apps the last list of each device and the templates |

Audio differs, because the sidecar owns the sound and its state. `AudioBloc` shows what the event stream of the phone says, and a failed request only adds a message. Closing the mode ends the stream, not the sound. When the phone is gone, the bloc keeps following it, so that the user learns why the sound ended.

## Drop outdated results

An answer can arrive after the user has moved on. It must then change nothing, and must not ask for a health check either.

- **Loads** use `restartable()`: a newer event ends the older handler. Check `emit.isDone` after every `await` before doing more than `emit`. The same event also clears: it drops the old value when nothing should be loaded any more.
- **Launches** must not be cancelled by a second click, and one on the old device must not block one on the new. The handler ignores a click while a launch is running. The bloc counts launches and resets, and drops a result whose number is no longer the newest.
- **Templates** can change while their list loads. `TemplatesBloc` counts the changes, and loads again if there was one. It also counts the editors that opened and closed, so that saving in one never closes the next.
- **Stops**: `AudioBloc` sends a stop only after a start on the same phone was answered. If it overtook the start, the sound would stay on.
- **Launcher icons**: `AppsBloc` owns one `AppIconCache` per shown list, and replaces it when the list, the device or readiness changes.

## Errors

A handler catches every error. A `SidecarException` has a message for the user. A failed load or launch asks `HealthMonitor` for a check, because the service may have stopped. Anything else is a bug: show a failure, and pass it to `addError`, which `AppBlocObserver` logs.

## Riverpod

`di/dependencies.dart` holds plain `Provider`s that create the client, the repositories, the sidecar and the monitors, and dispose them. `app_blocs.dart` reads them and passes them to constructors. A provider never holds state, and nothing else imports Riverpod.

## Test

| Part | How |
|---|---|
| Domain | Plain unit tests |
| Data | Repositories with `MockClient` from `http`, streams with `test/support/fake_event_server.dart`, the own sidecar with the compiled `test/support/fake_sidecar.dart` |
| Services and blocs | `FakeSidecarApi`, which implements every repository, with `FakeSidecar`. `Monitors` sets up health and devices for a feature's bloc |
| Widgets | `pumpApp` shows the whole page with the same fakes. `repositoriesFrom` overrides the repositories |

- `testSettingsBloc` in `test/support/settings_bloc_cases.dart` holds the cases that Mirror, Dex and Camera share. Run a new bloc with settings and a launch through it.
- Control time with `fakeAsync`. A `Completer` that a test completes inside it must be created inside it too.
- In a widget test, call `pumpRestart` after something that replaces a `restartable()` handler with an open `emit.onEach`. Its cancellation ends outside of the fake clock.
- Call `reportedErrors()` before creating a bloc: it looks up its observer only once.
