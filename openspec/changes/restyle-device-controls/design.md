# Design

## Context

ADR-0004 says: Remix when it has the control and its layout fits, otherwise Naked UI for the behavior and Mix for the look. Remix has an icon button and a tooltip, but no selectable row.

## Decisions

### D1: Refresh is a Naked UI button with a Remix tooltip

`RemixIconButton` requires a semantic label. With the tooltip, Windows reads the button as "Refresh devices. Refresh devices", where the Material button had the tooltip only. So, as ADR-0004 allows when Remix doesn't fit, `AppIconButton` is a `NakedButton` inside a `RemixTooltip`, drawn by a Mix `StyleBuilder` with a Remix `IconButtonStyler`.

### D2: The row is a `NakedButton` with Mix boxes

A `WidgetStateProvider` gives Mix the button's states, so `onHovered`, `onPressed`, `onDisabled` and `onFocusVisible` work. It counts the row as focused only while the row itself has the focus: Naked UI also counts focus on a button in the row, which would show two outlines. The row always has a transparent outline, because a Mix `Box` that gains or loses its foreground decoration rebuilds its content, and that took the focus from the Mirror button back to the row. Selection picks one of two styles, because a selected variant would be overridden by the hover variant. An inner box tints the row under its content on hover and press, so buttons in the row aren't dimmed.

A row that can't be selected is no `NakedButton`, so that screen readers don't get a disabled button where Material had none. It uses a controller that is always disabled.

The `selected` flag is set inside the `NakedButton`, so that it joins the button's semantics node. Naked UI doesn't export `MergeNakedButtonSemantics`, which would allow it outside.

### D3: One workaround for long clicks

naked_ui 2.0.0-rc.4 sees a click held for 500 ms as a long press and ignores it without a long-press action. `ClickOfAnyLength` passes one, records that it fired, and calls `onPressed` when the pointer is released over the control. It passes the action only while a pointer is down, which needs one frame between the press and the 500 ms. The app draws that frame after every pointer down.

## Risks

- Remove `ClickOfAnyLength` once a naked_ui release has the fix from its main branch.
