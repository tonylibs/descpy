# Tasks

Work test-first: write each test, see it fail, then implement. All work is in `descpy-app/` unless stated otherwise, and lands in one PR.

## 1. Preparation

- [x] 1.1 Change `isButtonEnabled` in `test/support/pump_app.dart` to read semantics (design D7); verify that all existing tests pass while the buttons are still Material
- [x] 1.2 Add `mix: ^2.5.0` and `remix: 1.0.0-rc.7` (exact) to `pubspec.yaml`; verify that `flutter pub get`, `flutter analyze`, `flutter test` and `flutter build windows --debug` pass, and stop to revisit the design if the Windows build fails

## 2. Tokens and theme

- [x] 2.1 Add `core/ui/tokens.dart` and `core/ui/app_theme.dart` with `AppTheme` (design D3), and use it in `app.dart`; verify with widget tests that tokens have the right values in light and dark mode, that they change when the system mode changes while the app is open, and that they are available in a dialog
- [x] 2.2 Write ADR-0003 in `docs/adr/` for Mix, Remix and Naked UI (design D1, D2 and D4), and add it to the index; verify that the index link opens it
- [x] 2.3 Add the rules to `AGENTS.md`: which library to use when, tokens instead of raw colors in features, and no `withMaterial`, `.onDark()` or `.onLight()`. Add `core/ui/` to the layout in `descpy-app/README.md`; verify that both match the code

## 3. Buttons

- [x] 3.1 Add `core/ui/button_styles.dart` with the primary and outlined styles (design D5); verify with widget tests that disabled, hovered, pressed and keyboard-focused buttons each differ from the normal look, that a mouse click doesn't show the focus outline, and that the outline has a contrast of at least 3:1 in both modes
- [x] 3.2 Change `OpenMirrorButton` to `RemixButton`, and its message colors to tokens; verify that the existing mirror tests pass unchanged, and with new tests that Tab then Enter launches a mirror, as does Tab then Space, and that neither does while the button is disabled
- [x] 3.3 Change `RetryButton` to `RemixButton`, on the banner and on the service-down view; verify that the existing health tests pass unchanged, including the ones in a narrow window, and that through `isButtonEnabled` they check that screen readers get a disabled "Retry" button while a check runs
- [x] 3.4 Add `AppButton` in `core/ui/`, so that a click held for half a second or longer still works (design, Risks), and use it for both buttons; verify with widget tests that clicks of any length activate the button once when released on it, and not at all when released elsewhere

## 4. Health views

- [x] 4.1 Restyle `HealthStatus`, `HealthBanner`, `ServiceDownView` and the header in `HealthShell` with tokens (design D6); verify that the existing tests pass unchanged, including the banner announcement
- [x] 4.2 Delete `status_colors.dart`; verify that `flutter analyze` is clean, and that a search of `lib/features/` finds no `Color(0x`, `Colors.`, `Theme.of` or `StatusColors`
- [x] 4.3 Verify with widget tests that the healthy page, the banner and the service-down view meet `textContrastGuideline` in light and dark mode
- [x] 4.4 After merging `list-devices` from `main`: give `MirrorButton` the `AppButton` and its message tokens, and move the colors and text of `DeviceTile` and `DevicesSection` to tokens (adds `$card`, `$selectedCard`, `$softOutline` and `$smallText`); verify that the device tests from `main` pass with only the test helpers changed, and that the contrast tests now cover the device list

## 5. Integration checks

- [x] 5.1 Run every `descpy-app` CI command listed in `AGENTS.md`; verify that all pass
- [x] 5.2 Run the app on Windows against the sidecar in light and dark mode, and go through: healthy, unhealthy and service stopped, using both the mouse and only the keyboard; verify the views match the spec, and take before and after screenshots for the PR
- [x] 5.3 Open a mirror once with a real device, and try once without one; verify that the button and its message behave as before, and record both results for the PR test plan

## Workflow follow-up

- Archive the change after review.
