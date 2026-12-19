import 'package:descpy_app/core/ui/tokens.dart';
import 'package:flutter/widgets.dart';
import 'package:remix/remix.dart';

const _minHeight = 40.0;
const _iconSize = 18.0;
const _cornerRadius = 8.0;

const _focusWidth = 2.0;
// Leaves a gap as wide as the outline between it and the button.
const _focusAlign = 3.0;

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
      // Painted over the button, so that focus doesn't change its size.
      ButtonStyler().foregroundDecoration(
        BoxDecorationMix(
          borderRadius: .circular(_cornerRadius),
          border: BoxBorderMix.all(
            BorderSideMix(
              color: focus(),
              width: _focusWidth,
              strokeAlign: _focusAlign,
            ),
          ),
        ),
      ),
    );
