import 'package:descpy_app/core/ui/button_styles.dart';
import 'package:descpy_app/core/ui/tokens.dart';
import 'package:flutter/widgets.dart';
import 'package:remix/remix.dart';

/// Radio buttons for choosing one of a few values, all of them visible.
///
/// Tab moves to the chosen one, and the arrow keys choose another.
class ChoiceGroup<T> extends StatelessWidget {
  const ChoiceGroup({
    required this.label,
    required this.choices,
    required this.value,
    required this.onChanged,
    super.key,
  });

  static const _targetSize = Size(0, 40);
  static const _ringSize = 20.0;
  static const _dotSize = 10.0;

  static final _style = RadioStyler()
      .size(_ringSize, _ringSize)
      .alignment(Alignment.center)
      .borderRadius(.circular(_ringSize / 2))
      .border(_ring($outline()))
      .indicator(
        BoxStyler()
            .size(_dotSize, _dotSize)
            .borderRadius(.circular(_dotSize / 2))
            .color($accent()),
      )
      .label(TextStyler().style($bodyText.mix()).color($text()))
      .onSelected(RadioStyler().border(_ring($accent())))
      .onHovered(RadioStyler().color($text().withValues(alpha: 0.08)))
      .onPressed(RadioStyler().color($text().withValues(alpha: 0.16)))
      .onDisabled(
        RadioStyler()
            .border(_ring($text().withValues(alpha: 0.38)))
            .indicator(BoxStyler().color($text().withValues(alpha: 0.38)))
            .label(TextStyler().color($text().withValues(alpha: 0.38))),
      )
      .onFocusVisible(
        RadioStyler().foregroundDecoration(
          focusOutline($text(), _ringSize / 2),
        ),
      );

  static BoxBorderMix _ring(Color color) =>
      BoxBorderMix.all(.color(color).width(2));

  /// The name of the group for screen readers. Show it next to the group.
  final String label;

  /// The text of each value, in the order to show them.
  final Map<T, String> choices;

  final T value;

  /// Null disables the group.
  final ValueChanged<T>? onChanged;

  @override
  Widget build(BuildContext context) {
    final onChanged = this.onChanged;
    return RemixRadioGroup<T>(
      groupValue: value,
      semanticLabel: label,
      // Never null, because none of the radio buttons can be cleared.
      onChanged: onChanged == null ? null : (value) => onChanged(value as T),
      child: Wrap(
        spacing: 20,
        children: [
          for (final MapEntry(key: value, value: text) in choices.entries)
            RemixRadio<T>(
              key: ValueKey(value),
              value: value,
              label: text,
              minimumTapTargetSize: _targetSize,
              style: _style,
            ),
        ],
      ),
    );
  }
}
