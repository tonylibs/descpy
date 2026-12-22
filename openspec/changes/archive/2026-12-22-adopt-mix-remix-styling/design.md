# Design

## Context

See [proposal.md](proposal.md) for motivation and [the spec](specs/app-appearance/spec.md) for requirements. What shapes the approach:

- The app uses `material_ui`, the package that replaces `flutter/material.dart`. Mix 2.5.0 still imports the old, deprecated library. The two have separate `Theme` classes, so Mix can't see the app's theme.
- Remix has two lines: stable 0.2.0 with an older API, and 1.0.0 release candidates. 1.0.0-rc.7 requires Naked UI 2.0.0-rc.4 or later and Mix 2.5.0 or later.
- Features must not import from each other, so shared styles belong in `core/`.
- The requirements of the `app-health` spec must still hold.

These points were tried in a throwaway copy of the app on Flutter 3.50.3:

| Checked | Result |
|---|---|
| Installing `mix` 2.5.0 and `remix` 1.0.0-rc.7 next to the current packages | Resolves; all existing tests still pass |
| Tokens set from the app's theme in `MaterialApp.builder` | Correct in light and dark, and follow a system change at runtime |
| `MixScope.withMaterial` | Returns Flutter's default purple instead of the app's green |
| `RemixButton` with Tab, Enter and Space | Reached, styled by `.onFocusVisible()`, and activated |
| `RemixButton` for screen readers | Button role, label and enabled state are exposed |
| `RemixButton` with an icon, 240 pixels wide, 2x text | No overflow |
| `RemixButton` clicked with the mouse held for half a second or longer (found later, in the real app) | Ignored, see Risks |

A Windows build with these packages has not been tried.

## Goals / Non-Goals

**Goals:**
- One place that decides colors, spacing and text styles.
- All Remix use sits behind `core/ui/`, so that an API change before 1.0 affects few files.
- Each step leaves the app working.

**Non-Goals:**
- A component library. `core/ui/` holds only what a screen uses.
- Wrappers around every Mix or Remix class.

## Decisions

### D1. Remix for controls, with our own styles
Controls use Remix widgets with stylers written in `core/ui/`.
*Alternative: a Remix preset installed with `remix_cli`.* It gives finished styles as source in the repo, but adds `build_runner`, generated files and another release candidate. Reconsider when a screen needs several complex controls, such as selects and dialogs. Moving later means some rework, because a preset brings its own theme files.
*Alternative: Mix only, with Material buttons.* Fewer dependencies, but two ways of styling, and no base for custom controls.

### D2. Which library for what
1. Remix has the control and its layout fits: Remix, with a style from `core/ui/`.
2. The layout doesn't fit: Naked UI for the behavior and Mix for the look, as a widget in `core/ui/`.
3. Nothing to interact with: Mix only.

`naked_ui` is not added to `pubspec.yaml` in this change, because nothing imports it. The first custom control adds it at the version that Remix resolves to.

### D3. The Material theme is the source of tokens
```
lib/core/ui/
  tokens.dart         # token names: colors, spacing, text styles
  app_theme.dart      # light and dark ThemeData, status colors, and AppTheme
  button_styles.dart  # primary and outlined button styles
```
`AppTheme` sits in `MaterialApp.builder`, above the Navigator, so that later dialogs and menus get the tokens too. It reads the `material_ui` theme and fills a `MixScope`: `$accent` from `colorScheme.primary`, `$textMuted` from `onSurfaceVariant`, `$danger` from `error`, text styles from `textTheme`, and so on. Only the green and amber status colors, which Material lacks, have their own light and dark values, taken unchanged from `StatusColors`.

`Scaffold` and plain `Text` therefore keep matching our own widgets, and no palette is written twice.
*Alternative: define all values as tokens and build `ThemeData` from them.* It would mean choosing the whole palette by hand instead of keeping the one Material derives from the green seed color.

### D4. No `withMaterial`, `.onDark()` or `.onLight()`
`MixScope.withMaterial` reads the wrong theme (see Context). `.onDark()` and `.onLight()` follow the system rather than the app's theme, so they would be wrong as soon as the app has its own light/dark setting. Light and dark differ only in token values.

### D5. Two button styles
`primaryButtonStyle` is filled, for "Open mirror". `outlinedButtonStyle` takes the foreground color token, because Retry appears both on the amber banner and on the plain page. Both share size, padding and an 8-pixel corner radius, and define hover, pressed, disabled and keyboard focus. The focus outline uses `.onFocusVisible()`, so a mouse click doesn't show it.

They are styles, not wrapper widgets: `RetryButton` and `OpenMirrorButton` already wrap the button with its logic.

### D6. Layout widgets stay
`Wrap`, `ConstrainedBox` and the `Semantics` around the banner stay. They solve narrow windows and announcements, and tests cover them. Mix replaces `Container`, `BoxDecoration` and text styling. `RemixCallout` is not used for the banner, which has a title, two texts and a button.

### D7. Tests check what users get
`isButtonEnabled` looks for Material's `ButtonStyleButton`. It will read the semantics instead: the label's node must be a button, and it is enabled if it has a tap action. That works for both Material and Remix buttons, so it can change first, while the buttons are still Material.

Contrast of text is tested with Flutter's `textContrastGuideline` in both modes. The focus outline's contrast is calculated from the token values. No screenshot tests are added, because their results differ between machines.

### D8. Versions
`remix` is pinned to exactly `1.0.0-rc.7`, since release candidates may contain breaking changes. `mix` uses `^2.5.0`. Updating Remix is a deliberate change, after reading its changelog.

## Risks / Trade-offs

- [Remix changes its API before 1.0] → Exact pin, and its styles live in one file.
- [Naked UI 2.0.0-rc.4 treats a click held for half a second or longer as a long press, so `RemixButton` ignores it] → `AppButton` in `core/ui/` wraps it and completes such a click. Remove the workaround once a release has the fix from their main branch.
- [Mix depends on a deprecated Flutter library, and a later Flutter release may remove it] → CI pins Flutter 3.50.3. Check [btwld/mix#1021](https://github.com/btwld/mix/issues/1021) before upgrading Flutter.
- [Remix is young and has a small community] → Only two buttons depend on it. Going back to Material means changing those and `button_styles.dart`.
- [The same color appears in Material's theme and in a token] → Tokens are read from the theme (D3), so they can't drift apart.
- [Someone uses a raw color in a feature] → A rule in `AGENTS.md` and code review. A custom lint isn't worth it yet.
