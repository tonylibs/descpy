import 'package:descpy_app/core/ui/button_styles.dart';
import 'package:descpy_app/core/ui/click_of_any_length.dart';
import 'package:flutter/widgets.dart';
import 'package:remix/remix.dart';

/// A button that shows only [icon], with [tooltip] saying what it does.
///
/// Use it instead of [RemixIconButton], which ignores a click held for half a
/// second or longer (see [ClickOfAnyLength]).
class AppIconButton extends StatelessWidget {
  const AppIconButton({
    required this.icon,
    required this.tooltip,
    required this.onPressed,
    super.key,
  });

  final IconData icon;

  /// Shown while the pointer or keyboard focus is on the button, and read by
  /// screen readers as its name.
  final String tooltip;

  /// Null disables the button.
  final VoidCallback? onPressed;

  @override
  Widget build(BuildContext context) {
    return RemixTooltip(
      tooltipChild: Text(tooltip),
      tooltipSemantics: tooltip,
      style: tooltipStyle,
      child: ClickOfAnyLength(
        onPressed: onPressed,
        builder: (onLongPress) => RemixIconButton(
          icon: icon,
          semanticLabel: tooltip,
          enabled: onPressed != null,
          onPressed: onPressed,
          onLongPress: onLongPress,
          style: iconButtonStyle,
        ),
      ),
    );
  }
}
