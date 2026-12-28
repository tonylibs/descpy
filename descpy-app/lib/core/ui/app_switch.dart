import 'package:descpy_app/core/ui/button_styles.dart';
import 'package:descpy_app/core/ui/tokens.dart';
import 'package:flutter/widgets.dart';
import 'package:remix/remix.dart';

/// Turns something on or off.
class AppSwitch extends StatelessWidget {
  const AppSwitch({
    required this.label,
    required this.isOn,
    required this.onChanged,
    super.key,
  });

  static const _targetSize = Size(48, 40);
  static const _trackWidth = 44.0;
  static const _trackHeight = 24.0;
  static const _thumbSize = 14.0;

  // The thumb is filled only while on, so that color isn't the only difference
  // besides its position.
  static final _style = SwitchStyler()
      .size(_trackWidth, _trackHeight)
      .padding(.symmetric(horizontal: 3))
      .borderRadius(.circular(_trackHeight / 2))
      .border(_ring($outline()))
      .thumb(_thumb($outline()))
      .onHovered(SwitchStyler().color($text().withValues(alpha: 0.08)))
      .onPressed(SwitchStyler().color($text().withValues(alpha: 0.16)))
      .onSelected(
        SwitchStyler()
            .color($accent())
            .border(_ring($accent()))
            .thumb(_thumb($onAccent()))
            .onHovered(SwitchStyler().color($accent().withValues(alpha: 0.9)))
            .onPressed(SwitchStyler().color($accent().withValues(alpha: 0.8))),
      )
      .onDisabled(
        SwitchStyler()
            .color($text().withValues(alpha: 0))
            .border(_ring($text().withValues(alpha: 0.38)))
            .thumb(_thumb($text().withValues(alpha: 0.38))),
      )
      .onFocusVisible(
        SwitchStyler().foregroundDecoration(
          focusOutline($text(), _trackHeight / 2),
        ),
      );

  static BoxBorderMix _ring(Color color) =>
      BoxBorderMix.all(.color(color).width(2));

  static BoxStyler _thumb(Color color) => BoxStyler()
      .size(_thumbSize, _thumbSize)
      .borderRadius(.circular(_thumbSize / 2))
      .color(color);

  /// The name for screen readers. Show it next to the switch.
  final String label;

  final bool isOn;

  /// Null disables the switch.
  final ValueChanged<bool>? onChanged;

  @override
  Widget build(BuildContext context) {
    return RemixSwitch(
      selected: isOn,
      semanticLabel: label,
      minimumTapTargetSize: _targetSize,
      onChanged: onChanged,
      style: _style,
    );
  }
}
