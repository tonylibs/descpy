Follow the in-force ADRs in `docs/adr/`, above all `0003` (exit codes, `SCRCPY_ENV`), `0004` (Mix and Remix), `0006` (layers), `0009` (dedicated features) and `0010` (Profiler). Write or update each test first and see it fail. The sidecar and the app change in the same PR.

## 1. Sidecar: list the apps of a device

- [x] 1.1 Add `domain/apps/entities.py` with `DeviceApp` (`name`, `package`, `kind`), `AppKind` and the package pattern, and `domain/apps/ports.py` with `AppLister` and `KnownApps`
- [x] 1.2 Test `parse_apps` in a new `tests/test_scrcpy_apps.py`: user and system apps, names of 29, 30 and 31 characters, a wrapped name between two short ones, several words, digits, dashes, emoji, non-Latin letters, a line break in a name, a blank name, CRLF, log lines before and after the list, an entry without a valid package, a repeated package, an empty list, and no header
- [x] 1.3 Add `parse_apps` and the listing to `ScrcpyAdapter`, with `SCRCPY_ENV`, the sidecar's `ADB` and a 30-second constant that tests can shorten. Test with fake executables: exact arguments, non-zero exit, a hang past the limit, tool missing, and that neither the error nor the log contains tool output
- [x] 1.4 Add the in-memory `KnownApps` adapter in `infrastructure/apps/`, and `ListApps` in `application/apps/`. Test the sort order, that a new list replaces the device's old one, that a failed listing keeps it, and that devices don't share packages

## 2. Sidecar: Default template and opening an app

- [x] 2.1 Add `DEFAULT_TEMPLATE` in `domain/templates/entities.py`, and the decorator that adds the package around `build_options_compiler()`. Test for the exact arguments of the spec, and that none of the forbidden flags appears
- [x] 2.2 Add `AppNotFoundError` to `domain/errors.py`, and map it to `404` in `api/errors.py`
- [x] 2.3 Add `RunApp` in `application/apps/`. Test on in-memory fakes: a known package starts without listing, an unknown one lists first, a package that is still missing raises `AppNotFoundError`, a package known only on another device is refused, and a failed listing starts nothing
- [x] 2.4 Set the window title to the app's name as in decision 11 of `design.md`, and keep the names in `KnownApps`. Test the exact arguments, names with emoji, quotes and a leading `--`, a sleeping app, NUL, a name of 40,000 characters, that the title follows the last list of the same device, and that a name runs no command when scrcpy is a batch file

## 3. Sidecar: endpoints

- [x] 3.1 Add `api/schemas/apps.py` (`extra="forbid"`, `DeviceSerial`, the package pattern with at most 255 characters), `api/routers/apps.py` behind `reject_web_pages`, the providers in `api/deps.py` with one `KnownApps` for the process, and the router in `main.py`. Give every test a fresh `KnownApps` in `conftest.py`
- [x] 3.2 Add `tests/test_apps_api.py` for all API scenarios of the `apps` spec with fake executables: `200` with sorted apps and with none, `202` with exact arguments, two apps at once, an app installed after the last list, odd serials and packages (`+com.android.chrome`, `?chrome`, `--record=x.mp4`), extra fields, `403`, `404`, `422`, `502` and `503` without tool output, and the OpenAPI schema
- [x] 3.3 Add an `integration` test that lists the apps of the device named in `DESCPY_TEST_SERIAL`, and is skipped without it
- [x] 3.4 Confirm that `test_architecture.py` and the existing Mirror, Dex and Profiler tests pass with their assertions unchanged
- [x] 3.5 Add `StartQueue` as in decision 9 of `design.md`, and let every listing and launch of `ScrcpyAdapter` wait for its turn. Test the order, the time for the copy, two devices, that a failing adb doesn't stop scrcpy, that a missing tool is reported at once, and over HTTP that apps, displays, Mirror and Dex share one queue
- [x] 3.6 Add sleeping apps to the list as in decision 10 of `design.md`. Test the parser, the exact adb command, an app that wakes between the two lists, that a failing or slow adb leaves the other apps, the order, and opening one through the API

## 4. App: API client

- [x] 4.1 Add `lib/core/api/device_app.dart`, and `fetchDeviceApps` and `runApp` to `SidecarApi`, `HttpSidecarApi` and `FakeSidecarApi`, both with a 35-second limit. Test malformed responses (a `SidecarException`), an unknown `kind`, a serial that needs URL encoding, the exact request body, and that an answer after 12 seconds is accepted while other calls keep their limit

## 5. App: shared widgets

- [x] 5.1 Add the tile color pairs to the tokens and `AppTheme` for light and dark mode. Test that each letter has a contrast of at least 4.5:1 on its tile, and that a package always gets the same pair
- [x] 5.2 Add `AppTextField` in `lib/core/ui/`, a styled `RemixTextField` with an accessible name and disabled, hovered and focused styles. Test typing, clearing, focus and the disabled state
- [x] 5.3 Add `LetterTile` in `lib/core/ui/`, on `NakedButton` with `ClickOfAnyLength`, with disabled, hovered, pressed, focused and busy styles. Test a click held for two seconds, Enter and Space, one semantics node with the full name, a busy tile that ignores activation, a long name at 2x text, and a name that starts with an emoji
- [x] 5.4 Let `HealthShell` take slivers. The existing health, Mirror and Dex tests pass with their assertions unchanged

## 6. App: Apps screen

- [x] 6.1 Add `lib/features/apps/apps_providers.dart`: the app list per serial, the saved lists, the shown device, the filter, the filtered apps and the reason why apps can't be opened. Test in a `ProviderContainer`: the saved list during a reload and after a failure, a reload when the device is ready again, no request while the device or descpy isn't ready, and search by name and package without regard to case or surrounding spaces
- [x] 6.2 Add the launch notifier, following the notifier rules in `AGENTS.md` (`ref.read` inside `AsyncValue.guard`, `final ref = this.ref` before an `await`). Test two launches at once, the three-second minimum with a fake clock, a repeated click, a failure that invalidates `healthProvider`, and a device or readiness change during a launch
- [x] 6.3 Add the Apps section: title with the device's name, search, filter, count, Refresh, and the grid as a `SliverGrid` whose tile height grows with the text scale, using tokens only
- [x] 6.4 Add the states: placeholder tiles, no target device, "No apps match", a filter without apps, "Couldn't load the apps." and "Couldn't open <name>." with Retry, and the disabled grid with its reason. Announce loading, opening, failures and the number of matches
- [x] 6.5 Add `AppMode.apps` and its card to `lib/app.dart`, and lay out the cards as in decision 8 of `design.md`. Test the rule for three and four cards at several widths
- [x] 6.6 Add `test/features/apps/apps_test.dart` for all app scenarios of the `apps` spec, including keyboard activation, unplugging and plugging in again, selecting another device, Retry for the right app on the right device, 500 apps with only the visible tiles built, and each state in a narrow window with 2x text
- [x] 6.7 Show a moon on the tiles of sleeping apps, and the note that explains it. Test the tile in each state, its name for screen readers, opening one, the name after Refresh, no note without sleeping apps, and the narrow window

## 7. Documentation

- [x] 7.1 Update `README.md` (features and endpoints), `descpy-api/README.md` (both endpoints, the 30-second limit, `404` and what `202` means) and `descpy-app/README.md`
- [x] 7.2 Update `descpy-api/ARCHITECTURE.md` (Apps, the Default template, the packages kept in memory) and `AGENTS.md` (Apps endpoints, the web page rule, `lib/features/apps/`)

## 8. Verification

- [x] 8.1 Run all CI checks listed in `AGENTS.md` for the repository root, `descpy-api/` and `descpy-app/`, with at least 80% coverage of the new code
- [x] 8.2 Break the implementation behind each new kind of test once, and confirm that the test fails
- [x] 8.3 Try it by hand on an emulator: first visit, later visit, Refresh, search, each filter, two apps at once, light and dark mode, keyboard only, and that Mirror and Dex still start
- [ ] 8.4 Try it by hand on a real phone, only after the project owner has named the phone and agreed: open two apps at once, search and filter. Compare the number of apps and a few long names with the phone. Install an app and Refresh. Unplug the phone and plug it in again. Note how long listing takes just after the phone starts and later
- [x] 8.5 On the same phone, check the open risks in `design.md`: open ten apps quickly one after another, and count the windows that are missing (decision 9) and the windows without the app, listen to the sound with two apps open, open the same app twice, and close a window to confirm that the app ends. Report the results to the project owner before merging
- [x] 8.6 Try it by hand with no device attached, and with the sidecar stopped
- [ ] 8.7 If a listing took longer than 20 seconds in 8.4, or windows usually need longer than three seconds to appear, adjust the limits, the spec and `design.md` before merging
- [ ] 8.8 Run `openspec validate add-apps-grid --type change --strict` before archiving. List the checks by hand in the PR test plan
