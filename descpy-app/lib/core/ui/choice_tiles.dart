import 'package:descpy_app/core/ui/button_styles.dart';
import 'package:descpy_app/core/ui/tokens.dart';
import 'package:flutter/widgets.dart';
import 'package:naked_ui/naked_ui.dart';
import 'package:remix/remix.dart';

/// Radio buttons like those of `ChoiceGroup`, but as tiles with a picture.
///
/// Tab moves to the chosen one, and the arrow keys choose another.
class ChoiceTiles<T> extends StatelessWidget {
  const ChoiceTiles({
    required this.label,
    required this.choices,
    required this.value,
    required this.onChanged,
    super.key,
  });

  static const _cornerRadius = 12.0;
  static const _minTileWidth = 80.0;

  static final _tileStyle = BoxStyler()
      .minWidth(_minTileWidth)
      .padding(.symmetric(horizontal: 12, vertical: 12))
      .borderRadius(.circular(_cornerRadius))
      .border(_edge($outline()))
      .onSelected(BoxStyler().color($selectedCard()).border(_edge($accent())))
      .onDisabled(BoxStyler().border(_edge($text().withValues(alpha: 0.12))))
      .onFocusVisible(
        BoxStyler().foregroundDecoration(focusOutline($text(), _cornerRadius)),
      );

  // Tints the tile under its content, also while it is chosen.
  static final _stateLayerStyle = BoxStyler()
      .borderRadius(.circular(8))
      .padding(.all(4))
      .onHovered(BoxStyler().color($text().withValues(alpha: 0.08)))
      .onPressed(BoxStyler().color($text().withValues(alpha: 0.16)));
  static final _iconStyle = IconStyler()
      .size(28)
      .color($textMuted())
      .onSelected(IconStyler().color($accent()))
      .onDisabled(IconStyler().color($text().withValues(alpha: 0.38)));
  static final _textStyle = TextStyler()
      .style($labelText.mix())
      .color($text())
      .onDisabled(TextStyler().color($text().withValues(alpha: 0.38)));

  static BoxBorderMix _edge(Color color) =>
      BoxBorderMix.all(.color(color).width(1));

  /// The name of the group for screen readers. Show it next to the group.
  final String label;

  /// The picture and text of each value, in the order to show them.
  final Map<T, ({IconData icon, String text})> choices;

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
        spacing: 8,
        runSpacing: 8,
        children: [
          for (final MapEntry(key: value, value: choice) in choices.entries)
            NakedRadio<T>(
              key: ValueKey(value),
              value: value,
              semanticLabel: choice.text,
              builder: (context, _, _) => _tile(context, choice),
            ),
        ],
      ),
    );
  }

  Widget _tile(BuildContext context, ({IconData icon, String text}) choice) {
    return StyleBuilder<BoxSpec>(
      style: _tileStyle,
      controller: NakedRadioState.controllerOf<T>(context),
      builder: (context, spec) => Box(
        styleSpec: StyleSpec(spec: spec),
        child: Box(
          style: _stateLayerStyle,
          child: Column(
            mainAxisSize: MainAxisSize.min,
            spacing: 4,
            children: [
              StyledIcon(icon: choice.icon, style: _iconStyle),
              StyledText(choice.text, style: _textStyle),
            ],
          ),
        ),
      ),
    );
  }
}
