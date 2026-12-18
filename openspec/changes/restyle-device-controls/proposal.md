# Proposal

## Why

`adopt-mix-remix-styling` moved the app to Mix tokens and Remix buttons, but left two controls of the Devices section as Material: the selectable device row (`Material` and `InkWell`) and the refresh `IconButton`. They don't follow ADR-0003, they style their states apart from the tokens, and the row has no visible keyboard focus.

## What Changes

- **App**: the refresh button becomes `AppIconButton`, a `RemixIconButton` with a `RemixTooltip`, styled with tokens.
- **App**: the device row becomes `SelectableRow`, built on Naked UI's `NakedButton` with a Mix look. Its states come from the tokens: hovered, pressed, selected, not selectable, and keyboard focus.
- **App**: `ClickOfAnyLength` takes over the workaround for naked_ui 2.0.0-rc.4, which ignores a click held for half a second or longer. `AppButton`, `AppIconButton` and `SelectableRow` share it. It offers the long-press action only while a pointer is down, so screen readers no longer get a long press that does nothing.
- **App**: `$tooltip` and `$onTooltip` tokens, and `naked_ui` as a direct, exactly pinned dependency.

Screen readers get the same nodes as before: the row is a selectable container, and a button only when it can be selected. The refresh button keeps its "Refresh devices" tooltip and also gets it as its name, which `RemixIconButton` requires.

Out of scope: other screens, and replacing `Icons` from `material_ui`.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `app-appearance`: selectable rows get the state, click, keyboard and focus requirements that buttons have.

## Impact

- **App code**: new `click_of_any_length.dart`, `app_icon_button.dart` and `selectable_row.dart` in `lib/core/ui/`, changes to `AppButton`, `button_styles.dart`, the tokens and `features/devices/`.
- **Tests**: `isRefreshEnabled` reads semantics. The device tests pass unchanged.
- **Dependencies**: `naked_ui: 2.0.0-rc.4`, the version Remix already uses.
- Builds on `adopt-mix-remix-styling`, which adds `app-appearance`: archive that change first.
