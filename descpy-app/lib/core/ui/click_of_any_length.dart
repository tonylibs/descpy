import 'package:flutter/widgets.dart';

/// Makes a naked_ui control react to a click held for half a second or longer.
///
/// naked_ui 2.0.0-rc.4 always treats such a click as a long press, and ignores
/// it unless the control has a long-press action. [builder] gets that action:
/// pass it to the control as `onLongPress`. It calls [onPressed] when the
/// pointer is released over the control. Its main branch handles this itself:
/// once that is released, remove this widget.
///
/// The action is only offered while a pointer is down on the control, so that
/// screen readers aren't offered a long press that does nothing.
class ClickOfAnyLength extends StatefulWidget {
  const ClickOfAnyLength({
    required this.onPressed,
    required this.builder,
    super.key,
  });

  /// Null disables the control.
  final VoidCallback? onPressed;

  final Widget Function(VoidCallback? onLongPress) builder;

  @override
  State<ClickOfAnyLength> createState() => _ClickOfAnyLengthState();
}

class _ClickOfAnyLengthState extends State<ClickOfAnyLength> {
  var _isPointerDown = false;
  var _isLongPress = false;

  void _pointerDown(PointerDownEvent event) {
    _isLongPress = false;
    if (!_isPointerDown) setState(() => _isPointerDown = true);
  }

  void _pointerUp(PointerUpEvent event) {
    final isInside = context.size?.contains(event.localPosition) ?? false;
    if (_isLongPress && isInside) widget.onPressed?.call();
    _release();
  }

  void _release() {
    _isLongPress = false;
    if (_isPointerDown && mounted) setState(() => _isPointerDown = false);
  }

  @override
  Widget build(BuildContext context) {
    final canPress = widget.onPressed != null && _isPointerDown;
    return Listener(
      onPointerDown: _pointerDown,
      onPointerUp: _pointerUp,
      onPointerCancel: (_) => _release(),
      child: widget.builder(canPress ? () => _isLongPress = true : null),
    );
  }
}
