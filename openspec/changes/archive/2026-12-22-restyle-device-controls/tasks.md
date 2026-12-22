# Tasks

Work test-first: write each test, see it fail, then implement. All work is in `descpy-app/` and lands in one PR.

## 1. Shared workaround

- [x] 1.1 Add `ClickOfAnyLength` in `core/ui/` and build `AppButton` on it (design D3); verify that the `AppButton` tests pass with a frame drawn after the pointer down, that screen readers get no long press, and that removing the workaround fails the two-second click tests

## 2. Refresh button

- [x] 2.1 Add `$tooltip` and `$onTooltip`, `iconButtonStyle` and `tooltipStyle`, and `AppIconButton` (design D1); verify with widget tests clicks of any length, release elsewhere, a name that is only the tooltip, Tab with Enter or Space, the tooltip on hover, disabled, hovered, pressed and focus looks, and tooltip text contrast of at least 4.5:1 in both modes
- [x] 2.2 Use it in `DevicesSection`, and make `isRefreshEnabled` read semantics; verify that the device tests pass unchanged

## 3. Device row

- [x] 3.1 Add `SelectableRow` in `core/ui/` (design D2); verify with widget tests clicks of any length on the row and on a button in it, Tab with Enter or Space, a row that can't be selected, its semantics, and its normal, selected, not selectable, hovered, pressed and focus looks
- [x] 3.2 Use it in `DeviceTile`; verify that the device tests pass unchanged and that `lib/features/` has no `Material`, `InkWell` or `IconButton`

## 4. Integration checks

- [x] 4.1 Update `AGENTS.md` and ADR-0004 for the new controls; verify that they match the code
- [x] 4.2 Run every `descpy-app` CI command listed in `AGENTS.md`; verify that all pass
- [x] 4.3 Run the app on Windows against the sidecar in light and dark mode, with the mouse and with only the keyboard: hover, press, select and focus a row, hold a click on it for two seconds, and refresh; record the results for the PR test plan. Found and fixed: the row kept its focus outline while its Mirror button had focus, and losing the outline moved the focus back to the row (design D2)
