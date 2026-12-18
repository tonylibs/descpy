import 'package:descpy_app/core/ui/click_of_any_length.dart';
import 'package:flutter/widgets.dart';
import 'package:remix/remix.dart';

/// The app's button. Use it instead of [RemixButton], which ignores a click
/// held for half a second or longer (see [ClickOfAnyLength]).
class AppButton extends StatelessWidget {
  const AppButton({
    required this.label,
    required this.style,
    required this.onPressed,
    this.leadingIcon,
    super.key,
  });

  final String label;
  final ButtonStyler style;
  final IconData? leadingIcon;

  /// Null disables the button.
  final VoidCallback? onPressed;

  @override
  Widget build(BuildContext context) {
    return ClickOfAnyLength(
      onPressed: onPressed,
      builder: (onLongPress) => RemixButton(
        label: label,
        leadingIcon: leadingIcon,
        style: style,
        onPressed: onPressed,
        onLongPress: onLongPress,
      ),
    );
  }
}
