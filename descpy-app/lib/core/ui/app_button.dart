import 'package:flutter/widgets.dart';
import 'package:remix/remix.dart';

/// The app's button. Use it instead of [RemixButton], which ignores a click
/// held for half a second or longer.
///
/// naked_ui 2.0.0-rc.4 always treats that as a long press. Its main branch does
/// so only for a button with a long-press action: once that is released, build
/// a plain [RemixButton] here.
class AppButton extends StatefulWidget {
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
  State<AppButton> createState() => _AppButtonState();
}

class _AppButtonState extends State<AppButton> {
  var _isLongPress = false;

  void _finishLongPress(PointerUpEvent event) {
    if (!_isLongPress) return;
    _isLongPress = false;
    final isInside = context.size?.contains(event.localPosition) ?? false;
    if (isInside) widget.onPressed?.call();
  }

  @override
  Widget build(BuildContext context) {
    return Listener(
      onPointerDown: (_) => _isLongPress = false,
      onPointerUp: _finishLongPress,
      child: RemixButton(
        label: widget.label,
        leadingIcon: widget.leadingIcon,
        style: widget.style,
        onPressed: widget.onPressed,
        onLongPress: widget.onPressed == null
            ? null
            : () => _isLongPress = true,
      ),
    );
  }
}
