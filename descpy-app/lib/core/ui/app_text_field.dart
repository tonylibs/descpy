import 'package:descpy_app/core/ui/button_styles.dart';
import 'package:descpy_app/core/ui/tokens.dart';
import 'package:flutter/widgets.dart';
import 'package:remix/remix.dart';

/// A one-line text field.
class AppTextField extends StatelessWidget {
  const AppTextField({
    required this.label,
    required this.onChanged,
    this.controller,
    this.icon,
    super.key,
  });

  static const _cornerRadius = 8.0;

  static final _iconStyle = IconStyler().size(20).color($textMuted());

  static final _style = TextFieldStyler()
      .minHeight(40)
      .padding(.symmetric(horizontal: 12, vertical: $spaceSmall()))
      .spacing($spaceSmall())
      .borderRadius(.circular(_cornerRadius))
      .border(.all(.color($outline())))
      .text(
        TextStyler()
            .style($bodyText.mix())
            .color($text())
            .selectionColor($accent().withValues(alpha: 0.3)),
      )
      .hintText(TextStyler().style($bodyText.mix()).color($textMuted()))
      .cursorColor($accent())
      .onHovered(TextFieldStyler().color($text().withValues(alpha: 0.06)))
      // Also after a click: unlike a button, a field keeps taking the keys.
      .onFocused(
        TextFieldStyler().foregroundDecoration(
          focusOutline($text(), _cornerRadius),
        ),
      )
      .onDisabled(
        TextFieldStyler()
            .border(.all(.color($text().withValues(alpha: 0.12))))
            .text(TextStyler().color($text().withValues(alpha: 0.38)))
            .hintText(TextStyler().color($text().withValues(alpha: 0.38))),
      );

  /// The name for screen readers, also shown while the field is empty.
  final String label;

  /// Null disables the field.
  final ValueChanged<String>? onChanged;

  final TextEditingController? controller;

  /// Shown before the text.
  final IconData? icon;

  @override
  Widget build(BuildContext context) {
    return RemixTextField(
      controller: controller,
      enabled: onChanged != null,
      onChanged: onChanged,
      hintText: label,
      semanticLabel: label,
      // Otherwise the hint text, which would be read as well.
      semanticHint: '',
      leading: switch (icon) {
        final icon? => StyledIcon(icon: icon, style: _iconStyle),
        null => null,
      },
      style: _style,
    );
  }
}
