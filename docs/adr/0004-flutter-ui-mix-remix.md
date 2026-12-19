# ADR-0004: Style the Flutter app with Mix, and build controls on Remix

**Date**: 2026-12-18
**Status**: accepted
**Deciders**: Project owner; Claude Code (research assist)

## Context

The app styled each widget by hand on top of Material, with a separate class for the success and warning colors that Material lacks. The planned screens need more: selectable device rows, template forms, dialogs and session states. Three Flutter libraries that are made to work together cover this: Mix (styles and design tokens), Naked UI (keyboard, focus and screen reader behavior, with nothing drawn) and Remix (controls that combine the two).

The app uses `material_ui`, while Mix 2.5.0 still imports the deprecated `flutter/material.dart`. Each has its own `Theme` class, so Mix can't see the app's theme.

## Decision

1. **Which library for what**:

| Case | Use |
|---|---|
| Remix has the control and its layout fits | Remix, with a style from `lib/core/ui/` |
| It is interactive, but Remix's layout doesn't fit | Naked UI for the behavior and Mix for the look, as a widget in `lib/core/ui/` |
| Nothing to interact with | Mix only |

2. **Our own styles**: styles are written by hand in `lib/core/ui/`, without Remix's presets or code generation.
3. **Tokens come from the Material theme**: `AppTheme` reads the `material_ui` theme and fills the Mix tokens. Features use tokens, never raw colors.
4. **No `MixScope.withMaterial`, `.onDark()` or `.onLight()`**: the first reads the wrong theme and returns Flutter's default colors. The others follow the system instead of the app's theme.
5. **Versions**: Remix is pinned to an exact release candidate until 1.0. The stable 0.2.0 has an older, different API.

## Alternatives Considered

### Alternative 1: A Remix preset, installed with `remix_cli`
- **Pros**: Finished styles for about thirty controls, as source in our repo.
- **Cons**: Adds `build_runner`, generated files and another release candidate.
- **Why not**: Too much for two buttons. Reconsider when a screen needs several complex controls.

### Alternative 2: Mix only, with Material buttons
- **Pros**: One dependency, and a stable one.
- **Cons**: Two ways of styling, and no base for custom controls.
- **Why not**: The device row would need its keyboard and screen reader behavior written by hand.

### Alternative 3: Material only
- **Pros**: No new dependencies.
- **Cons**: Status colors and custom states stay outside the theme, and each screen repeats them.
- **Why not**: The cost grows with every screen.

## Consequences

### Positive
- Colors and text styles are decided in one place, and `Scaffold` and plain `Text` match our own widgets.
- Custom controls get tested keyboard and screen reader behavior.

### Negative
- Material no longer guarantees contrast, focus and disabled states. The `app-appearance` spec and its tests do.
- Contributors have to learn Mix's styling syntax.

### Risks
- With Naked UI 2.0.0-rc.4, every button ignores a click held for half a second or longer. `ClickOfAnyLength` works around it for `AppButton`, `AppIconButton` and `SelectableRow`. The fix is on their main branch, not in a release yet.
- Remix may change its API before 1.0. The exact pin and keeping styles in `lib/core/ui/` limit the work.
- A later Flutter release may remove `flutter/material.dart`, which Mix needs. Check [btwld/mix#1021](https://github.com/btwld/mix/issues/1021) before upgrading Flutter.
