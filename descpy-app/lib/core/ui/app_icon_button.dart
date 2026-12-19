import 'package:descpy_app/core/ui/button_styles.dart';
import 'package:descpy_app/core/ui/click_of_any_length.dart';
import 'package:flutter/widgets.dart';
import 'package:naked_ui/naked_ui.dart';
import 'package:remix/remix.dart';

/// A button that shows only [icon], with [tooltip] saying what it does.
///
/// Built on [NakedButton], not [RemixIconButton]: that one requires a
/// semantic label, and with the tooltip Windows screen readers would read the
/// name twice. It also handles a click of any length (see [ClickOfAnyLength]).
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
        builder: (onLongPress) => NakedButton(
          onPressed: onPressed,
          onLongPress: onLongPress,
          builder: (context, _, _) => StyleBuilder<IconButtonSpec>(
            style: iconButtonStyle,
            controller: NakedButtonState.controllerOf(context),
            builder: (context, spec) => Box(
              styleSpec: spec.container,
              child: StyledIcon(icon: icon, styleSpec: spec.icon),
            ),
          ),
        ),
      ),
    );
  }
}
