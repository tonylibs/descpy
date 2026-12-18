# Proposal

## Why

The app styles widgets one by one with Material defaults plus a separate `StatusColors` class, because Material has no success or warning color. The next screens (device list, templates, sessions) need controls and states that Material doesn't cover well, such as a selectable device row. A shared set of styles is cheapest to add now, while the app has two buttons and one banner.

## What Changes

- **Dependencies**: add Mix (styles and design tokens) and Remix (controls styled with Mix). Remix brings in Naked UI, which supplies keyboard, focus and screen reader behavior.
- **Tokens**: define the app's colors, spacing and text styles once, with light and dark values. The green and amber stay as they are.
- **Buttons**: rebuild "Open mirror" and "Retry" on Remix with our own styles. Their corners become less round; labels, positions and behavior stay the same.
- **Health views**: restyle the status, the banner and the service-down view with tokens, and remove `StatusColors`. Texts, layout and screen reader announcements don't change.
- **Keyboard focus**: buttons get a clear outline when reached with the keyboard.
- **Rules for later screens**: record the decision in an ADR, and add to `AGENTS.md` which library to use when.

Out of scope:

- Replacing `MaterialApp`, `Scaffold` or the Material icons.
- Remix's ready-made presets and its `remix_cli` installer. They add code generation, which two buttons don't justify.
- Controls that no screen uses yet, including the device row.
- A light/dark setting in the app. It keeps following the system.

## Capabilities

### New Capabilities
- `app-appearance`: how the app looks in light and dark mode, how readable it is, and how its controls show their state and respond to the keyboard. Material has provided this so far. With our own styles, it becomes our job to guarantee it.

### Modified Capabilities
<!-- None. The `app-health` requirements still hold unchanged. -->

## Impact

- **App code**: a new `lib/core/ui/` folder, and changes to `app.dart`, `features/health/` and `OpenMirrorButton`, which `list-devices` renamed to `MirrorButton`. `status_colors.dart` is deleted. After merging `list-devices`, the colors and text of `features/devices/` also come from tokens, while its selectable row and refresh button stay Material for now.
- **Tests**: the `isButtonEnabled` helper looks for Material buttons, so it has to change. The existing widget tests otherwise stay as they are and show that behavior is preserved.
- **Dependencies**: `mix`, and `remix` pinned to a release candidate. No code generation.
- **API**: none.
- **Docs**: a new ADR-0003, `AGENTS.md` and `descpy-app/README.md`.
