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
    this.focusNode,
    this.placeholder,
    this.icon,
    this.errorText,
    this.onSubmitted,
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
      .helperText(TextStyler().style($smallText.mix()).color($danger()))
      .variant(
        ContextVariant.widgetState(.error),
        TextFieldStyler().border(.all(.color($danger()).width(2))),
      )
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

  /// The name for screen readers.
  final String label;

  /// Shown while the field is empty. The [label] if it is null.
  final String? placeholder;

  /// Null disables the field.
  final ValueChanged<String>? onChanged;

  final TextEditingController? controller;
  final FocusNode? focusNode;

  /// What is wrong with the text. Shown below the field, and announced to screen
  /// readers.
  final String? errorText;

  /// Called when the user presses Enter.
  final VoidCallback? onSubmitted;

  /// Shown before the text.
  final IconData? icon;

  @override
  Widget build(BuildContext context) {
    return RemixTextField(
      controller: controller,
      focusNode: focusNode,
      error: errorText != null,
      helperText: errorText,
      onSubmitted: switch (onSubmitted) {
        final onSubmitted? => (_) => onSubmitted(),
        null => null,
      },
      enabled: onChanged != null,
      onChanged: onChanged,
      hintText: placeholder ?? label,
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
