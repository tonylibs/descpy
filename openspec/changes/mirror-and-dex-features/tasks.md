Follow `docs/adr/0001` to `0004` and `0006` to `0008`. Write each test first and see it fail.

## 1. Catalogue

- [x] 1.1 Add `UnknownFeatureError` and `InvalidChoiceError` to `domain/errors.py`
- [x] 1.2 Add the feature, option, device option and choice entities to `domain/features/entities.py`, with checking of values, defaults for left-out options, and building of `ScrcpyOptions`; two sources that set the same field raise an error
- [x] 1.3 Add Mirror and Dex to `domain/features/catalogue.py` with the choices and flags of the `features` spec
- [x] 1.4 Test every combination of every feature: it builds valid `ScrcpyOptions`, keeps the fixed behavior and never has `no_control`, `start_app` or `no_vd_system_decorations`; also test that ids are unique and each default is one of the choices
- [x] 1.5 Test that a feature made up in the test is listed, run and pre-filled without other changes

## 2. Saved choices

- [x] 2.1 Add the `ChoiceStore` port, the `feature_choices` model in `infrastructure/repositories/features/` and the hand-written migration `0002`
- [x] 2.2 Implement the repository with `SqliteBase.run`, and test it with a real database: saving replaces one feature's values only, values survive a new `SqliteBase`, and a database at `0001` is upgraded

## 3. scrcpy

- [x] 3.1 Give `ProcessRunner.run` an optional `env` that is added to the inherited one
- [x] 3.2 Add `list_displays` to `ScrcpyAdapter`, with a time limit of 8 seconds, the SDL variable and the sidecar's adb; test with fake executables: one and several displays, unknown size, log lines, CRLF, no display, non-zero exit, timeout, and no tool output in the error
- [x] 3.3 Add `launch` to `ScrcpyAdapter`, which takes `ScrcpyOptions`, and add the ports for both
- [x] 3.4 Add an integration test that lists the displays of a ready device, skipped unless `DESCPY_TEST_SERIAL` names the device, so that the tests never use a phone on their own

## 4. Use cases and API

- [x] 4.1 Add `ListFeatures`, `ListChoices` and `RunFeature` with tests that need no HTTP, process or database: pre-filled values, ignored outdated values, a display that is gone, launch before save, nothing saved after a failed launch, and a failed save that is only logged
- [x] 4.2 Add the schemas, providers and router for `GET /features`, `GET /features/{feature_id}/options/{option_id}/choices` and `POST /features/{feature_id}/run`, behind `reject_web_pages`, and map the new errors to `404` and `422`
- [x] 4.3 Test the endpoints with fake executables: the scrcpy arguments of both features, `202` without waiting, the sidecar's adb, odd serials, invalid bodies, `403`, `404`, `422`, `502` and `503`, and that errors never repeat the client's input or tool output
- [x] 4.4 Remove `POST /poc/mirror`, its schema and its tests, after moving what they cover to the new endpoints

## 5. App: data

- [x] 5.1 Add the feature models and the three calls to `SidecarApi`, `HttpSidecarApi` and `FakeSidecarApi`; map malformed answers to a `SidecarException`; remove `openMirror`
- [x] 5.2 Add `targetDeviceProvider` to `core/devices/`: the selected device, or the only ready one
- [x] 5.3 Add the providers in `features/launcher/`: features, choices per device, the user's changes, and the launch, which checks health again after a failure and ignores an outdated result

## 6. App: screens

- [x] 6.1 Add `ChoiceGroup` to `core/ui/` on `RemixRadioGroup`, with hovered, pressed, focused and disabled styles; test the keyboard, screen reader output, contrast and a click held for two seconds
- [x] 6.2 Add the features section: the features, their options, the reason and refresh button of a device option, and Run with the device's name, the reason when disabled, and the result
- [x] 6.3 Join it with the devices section in `app.dart`, and remove `features/mirror/` and the action on device rows
- [x] 6.4 Test the scenarios of the `features` spec for the app, including a made-up feature from the API, a late answer for another device, and a narrow window with text at twice the size

## 7. Documentation

- [x] 7.1 Update both READMEs, `descpy-api/ARCHITECTURE.md` (how to add a feature or option, and the list of exceptions) and `AGENTS.md`

## 8. Verification

- [x] 8.1 Run all checks listed in `AGENTS.md` for both projects, and check that coverage of the new code is at least 80%
- [x] 8.2 Break the code behind each new kind of test once and see the test fail
- [x] 8.3 With the sidecar, the app and `emulator-5554`: run Mirror with the defaults, with other choices and on a simulated second display; run Dex at two resolutions and with both ways to close; restart both and see the choices pre-filled; remove the second display and see the main screen selected. Don't use the physical phone that is also attached
- [x] 8.4 Run the app with no ready device, and with the sidecar stopped
- [x] 8.5 Review the diff for quality and security, and fix what is found
- [x] 8.6 Run `openspec validate mirror-and-dex-features --type change --strict`
- [x] 8.7 Open a PR to `main` with a test plan that lists the results of 8.3 and 8.4, and says that no physical phone was used
