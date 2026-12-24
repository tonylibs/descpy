All paths are in `descpy-app/` unless they start with `docs/`, `openspec/` or `AGENTS.md`. Paths in `core/`, `di/` and `features/` are in `lib/`. Follow `design.md` and ADR-0016, and keep to ADR-0001, ADR-0004, ADR-0005, ADR-0009 and ADR-0012 in `docs/adr/`. Write each test before the code it covers, and see it fail. Tests mirror `lib/`. Commit at least after each section, with moved files and changed behavior in separate commits, and with `dart format`, `flutter analyze` and `flutter test` passing.

## 1. Baseline and foundations

- [x] 1.1 Merge `main`, and compare `lib/` with what `design.md` describes (`5edcb0f`). Update this change first if state or sidecar calls were added since. Run `flutter test` and record the number of passing tests (398 at `5edcb0f`).
- [x] 1.2 Before changing any code, add widget tests for what the spec promises and no test covers yet: the focus stays on a mode card after changing the mode with the keyboard, edits are kept and the launch status is gone after returning to a mode, and a selected device and loaded settings stay during a service restart.
- [x] 1.3 Add `flutter_bloc`, `bloc_concurrency` and `equatable` to `pubspec.yaml`, and commit the lock file.
- [x] 1.4 Add `test/architecture_test.dart` with the rules of design decision 10 as functions over a path and source text. Test each rule with an invalid example. Apply to `lib/` the rules that already hold, and list the others as pending in the file.

## 2. Domain and data layers

- [x] 2.1 Move the shared entities (`Device`, `HealthReport`, `WindowMode`, `SidecarState`) and `SidecarException` to `core/domain/`, and the others to the `domain/` of their feature (`MirrorSettings` and `DeviceDisplay`, `DexSettings`, `CameraSettings`, `DeviceApp`). Only imports change.
- [x] 2.2 Declare the repository interfaces with the method names of `SidecarApi`: `HealthRepository` and `DevicesRepository` in `core/domain/`, and `MirrorRepository`, `DexRepository`, `CameraRepository` and `AppsRepository` in their features. Let `FakeSidecarApi` implement all of them.
- [x] 2.3 Extract `SidecarClient` from `HttpSidecarApi` into `core/data/`: requests, time limits, decoding, and mapping failures to `SidecarException`. Keep the cases of `http_sidecar_api_test.dart` that cover this.
- [x] 2.4 Implement the six repositories on it, with the event stream in `HttpDevicesRepository` unchanged. Change the API tests to create the class of their feature, and keep every expected request and answer. Delete `SidecarApi` and `HttpSidecarApi`.
- [x] 2.5 Move JSON (`fromJson`, `toRunJson`, `parseList`, `apiValue`, `parse`) from the entities to the data layer of each feature. The API tests pass unchanged.
- [x] 2.6 Move labels to extensions in the presentation layer, so that widgets still write `quality.label`.
- [x] 2.7 Let the entities extend `Equatable` in place of handwritten equality and Flutter's `@immutable`, and give `Device` value equality. Test that two equal devices are equal and that each field counts.
- [x] 2.8 Move `AppConfig`, `SidecarProcess` and `SidecarLog` to `core/data/`. `SidecarProcess` takes a `HealthRepository`. Their tests pass with only the setup changed.
- [x] 2.9 Create `di/dependencies.dart` with the providers for the configuration, `SidecarClient` and the repositories, each disposing what it creates. Point the remaining state providers to it. Add one function in `test/support/` that replaces all repositories with a `FakeSidecarApi`, and use it in `pump_app.dart` and the provider tests.
- [x] 2.10 Enable the rules for domain and data in `test/architecture_test.dart`.

## 3. Sidecar and health

- [x] 3.1 Add `CurrentValue<T>` in `core/application/`. Test that a late listener gets the current value first, that a change made while subscribing isn't lost, that several listeners work, and that closing ends the streams.
- [x] 3.2 Add the `Sidecar` interface to `core/domain/`, and `OwnSidecar` and `ExternalSidecar` to `core/data/`. Port the two cases of `sidecar_provider_test.dart`.
- [x] 3.3 Add `HealthState` and `HealthMonitor`. Port every case of `health_providers_test.dart`. Add cases for: only the newest check counts, a requested check keeps the last error until it ends, a new start clears the error while `isFirstCheck` stays false, a failed check drops the report, and no request is made while the sidecar isn't running.
- [x] 3.4 Add `HealthBloc` in `core/presentation/` with events to follow the monitor, to check again, and to start the sidecar again and check. Test each event.
- [x] 3.5 Add `app_blocs.dart` with `HealthBloc`, created at once so that the sidecar starts with the app, and put it around the page in `app.dart`. Install `AppBlocObserver` in `main.dart`, and test that it logs an error with its stack trace.
- [x] 3.6 Move `HealthShell`, `ServiceDownView` and `RetryButton` to `HealthBloc`. Replace `FakeSidecarNotifier` with `FakeSidecar`. `health_shell_test.dart` and `own_sidecar_test.dart` pass with unchanged expectations.
- [x] 3.7 Turn `healthProvider`, `isHealthyProvider`, `canMirrorProvider` and `sidecarProvider` into temporary providers that only forward the monitor, marked for deletion in 9.2, for the features that haven't moved.

## 4. Devices

- [x] 4.1 Add `DevicesState` and `DeviceMonitor`, with the reconnecting of `_DeviceFollower` unchanged and the selection included. Port every case of `device_providers_test.dart`, including the connection being closed on `stop()`.
- [x] 4.2 Add `RunTarget` and `watchRunTarget`. Test each combination of readiness and devices, and that equal values aren't repeated.
- [x] 4.3 Add `DevicesBloc`: follows devices while healthy, stops and forgets otherwise, refreshes, selects, and asks for one health check per series of failures. Test it with both monitors and `FakeSidecarApi`.
- [x] 4.4 Create `DevicesBloc` in `app_blocs.dart`, and move `DevicesSection` to it. `devices_section_test.dart` passes with unchanged expectations. Turn the device providers that other features still use into temporary forwarding ones.

## 5. Mirror

- [x] 5.1 Move `MirrorDraft` and the fallback to the main screen to the domain, with tests.
- [x] 5.2 Write tests for `MirrorBloc`: opening loads the settings, a failed load checks health and can be retried, edits apply over the saved settings and stay after closing, displays load for the target device and fall back to the main screen, and becoming healthy again loads the settings again while a restart doesn't.
- [x] 5.3 Write tests for its launches: two quick run events start one launch, a result is dropped after closing, after a change of device and after losing readiness, a dropped failure doesn't check health, a launch on a new device isn't blocked by one on the old, and an error that isn't a `SidecarException` is shown and reported.
- [x] 5.4 Add `LaunchStatus` in `core/presentation/`, with the function that turns an error into the text for the user, and move `LaunchBar` to it. Until sections 6 and 7 are done, Dex and Camera convert their old launch state where they use it.
- [x] 5.5 Implement `features/mirror/presentation/bloc/` until 5.2 and 5.3 pass: `restartable()` for loads, attempt numbers for launches.
- [x] 5.6 Move the Mirror widgets to `MirrorBloc`, send the opened and closed events from `app.dart`, and delete `mirror_providers.dart`. `mirror_test.dart` passes with unchanged expectations.

## 6. Dex

- [x] 6.1 Move `DexDraft` to the domain. Write tests for `DexBloc` with the cases of 5.2 and 5.3 that apply (no displays), then implement it.
- [x] 6.2 Move the Dex widgets to it and delete `dex_providers.dart`. `dex_test.dart` passes with unchanged expectations.

## 7. Camera

- [x] 7.1 Move `CameraDraft` and the rule that a device needs Android 12 to the domain of Camera, with tests.
- [x] 7.2 Write tests for `CameraBloc` with the cases of 5.2 and 5.3 that apply (no displays), then implement it.
- [x] 7.3 Move the Camera widgets and the mode card to them and delete `camera_providers.dart`. `camera_test.dart` passes with unchanged expectations.

## 8. Apps

- [x] 8.1 Move `AppFilter` and `matchingApps` to the domain, with their tests, and the texts of `AppFilter` to the presentation layer.
- [x] 8.2 Port every other case of `apps_providers_test.dart` to `AppsBloc`, including the last list of each device, the shown device while none is ready, `minOpeningTime` and two apps opening at once. Add cases for a newer refresh that finishes first, and for closing during a load and during a launch.
- [x] 8.3 Implement `AppsBloc` and `AppFilterCubit`.
- [x] 8.4 Move `AppIconCache` to `features/apps/application/` with an `AppsRepository`, and keep the cases of `app_icons_cache_test.dart`. Let `AppsBloc` own it. Test that a refresh with an equal list still replaces it, that closing, losing readiness and changing the device dispose it, that a late icon is dropped, and that a sleeping app asks for none. Delete `app_icons.dart`.
- [x] 8.5 Move `AppsSection` and `AppGrid` to them, with selectors so that opening one app doesn't rebuild the whole page. The search text stays in the widget. Delete `apps_providers.dart`. In `apps_test.dart`, change only the test that invalidates `healthProvider`, which now sends an event to `HealthBloc`. The icon tests also pump once more, because the icons of a frame are requested after all its events.

## 9. Page and cleanup

- [x] 9.1 Add `app_mode.dart` with `AppMode` and `AppModeCubit`. In `app.dart`, open the first mode when the page starts, and send closed and opened events on every change.
- [x] 9.2 Delete `appModeProvider` and all temporary providers, and search `lib/` and `test/` for leftovers of the old names and of `core/api/`.
- [x] 9.3 Enable every rule in `test/architecture_test.dart`. Break each rule once in `lib/`, see the test name the file, and revert.
- [x] 9.4 Compare the tests with the baseline of 1.1: no case is missing, and the diff of the widget and API tests shows only setup changes.

## 10. Documentation

- [x] 10.1 Write `ARCHITECTURE.md`: the layers and their rules, where each part of a new feature belongs, when to use a Bloc, a Cubit or an application service, how blocs share state, opened and closed events, dropping outdated results, what Riverpod is for, and how to test each layer.
- [x] 10.2 Shorten the state rules in the "Architecture (descpy-app)" section of `AGENTS.md` to the new ones, with links to `ARCHITECTURE.md` and ADR-0016. Remove the rules about `ref`, `AsyncValue.guard` and `invalidate`, and correct the paths and class names.
- [x] 10.3 Update the layout section of `README.md`.

## 11. Verification

- [x] 11.1 Run `flutter pub get`, `dart format --output=none --set-exit-if-changed lib test`, `flutter analyze`, `flutter test` and `flutter build windows --debug`. Check that coverage of the new blocs, services and repositories is at least 80%.
- [ ] 11.2 Try the app with a real device: all four modes, switching modes and devices during a launch, unplugging, and refreshing. Then try it without a device.
- [x] 11.3 Try a Windows release build that starts its own sidecar: end the sidecar process and see the page stay and recover, then close the app and see nothing left running (ADR-0012).
- [x] 11.4 Review the diff with the `flutter-reviewer` agent, and fix what it finds to be important.
- [x] 11.5 Run `openspec validate re-architect-app-with-bloc --type change --strict`.
- [x] 11.6 Open one pull request with a test plan that lists the runs with and without a device.
