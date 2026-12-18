import 'package:descpy_app/core/ui/tokens.dart';
import 'package:flutter/widgets.dart';
import 'package:remix/remix.dart';

const _minHeight = 40.0;
const _iconSize = 18.0;
const _cornerRadius = 8.0;

const _iconButtonSize = 40.0;
const _iconButtonIconSize = 24.0;

const _focusWidth = 2.0;
// Leaves a gap as wide as the outline between it and the control.
const _focusAlign = 3.0;

/// The keyboard focus outline of a control with these corners, in [color].
///
/// Use it as the control's foreground decoration: painted over the control,
/// so that focus doesn't change its size.
BoxDecorationMix focusOutline(ColorToken color, double cornerRadius) =>
    BoxDecorationMix(
      borderRadius: .circular(cornerRadius),
      border: BoxBorderMix.all(
        BorderSideMix(
          color: color(),
          width: _focusWidth,
          strokeAlign: _focusAlign,
        ),
      ),
    );

/// The main action of a page.
final primaryButtonStyle = _baseStyle(foreground: $onAccent, focus: $text)
    .color($accent())
    .onHovered(ButtonStyler().color($accent().withValues(alpha: 0.9)))
    .onPressed(ButtonStyler().color($accent().withValues(alpha: 0.8)))
    .onDisabled(_disabledStyle.color($text().withValues(alpha: 0.12)));

/// A secondary action. [foreground] has to be readable on what is behind it.
ButtonStyler outlinedButtonStyle(ColorToken foreground) =>
    _baseStyle(foreground: foreground, focus: foreground)
        .border(_outline($outline()))
        .onHovered(ButtonStyler().color(foreground().withValues(alpha: 0.08)))
        .onPressed(ButtonStyler().color(foreground().withValues(alpha: 0.16)))
        .onDisabled(
          _disabledStyle.border(_outline($text().withValues(alpha: 0.12))),
        );

/// A button that shows only an icon, on the page background.
final iconButtonStyle = IconButtonStyler()
    .size(_iconButtonSize, _iconButtonSize)
    .alignment(Alignment.center)
    .borderRadius(.circular(_cornerRadius))
    .iconColor($textMuted())
    .iconSize(_iconButtonIconSize)
    .onHovered(IconButtonStyler().color($text().withValues(alpha: 0.08)))
    .onPressed(IconButtonStyler().color($text().withValues(alpha: 0.16)))
    .onDisabled(IconButtonStyler().iconColor($text().withValues(alpha: 0.38)))
    .onFocusVisible(
      IconButtonStyler().foregroundDecoration(
        focusOutline($text, _cornerRadius),
      ),
    );

/// The short text shown while the pointer is over a control.
final tooltipStyle = TooltipStyler()
    .color($tooltip())
    .padding(.symmetric(horizontal: $spaceSmall(), vertical: 4))
    .borderRadius(.circular(4))
    .label(TextStyler().style($smallText.mix()).color($onTooltip()));

final _disabledStyle = ButtonStyler()
    .labelColor($text().withValues(alpha: 0.38))
    .iconColor($text().withValues(alpha: 0.38));

BoxBorderMix _outline(Color color) => BoxBorderMix.all(.color(color));

ButtonStyler _baseStyle({
  required ColorToken foreground,
  required ColorToken focus,
}) => ButtonStyler()
    .minHeight(_minHeight)
    .padding(.symmetric(horizontal: $spaceMedium(), vertical: $spaceSmall()))
    .spacing($spaceSmall())
    .borderRadius(.circular(_cornerRadius))
    .labelStyle($labelText.mix())
    .labelColor(foreground())
    .iconColor(foreground())
    .iconSize(_iconSize)
    .onFocusVisible(
      ButtonStyler().foregroundDecoration(focusOutline(focus, _cornerRadius)),
    );
