import 'dart:math';

import 'package:descpy_app/core/ui/app_button.dart';
import 'package:descpy_app/core/ui/button_styles.dart';
import 'package:descpy_app/core/ui/tokens.dart';
import 'package:flutter/widgets.dart';
import 'package:material_ui/material_ui.dart' show Material, MaterialType;
import 'package:mix/mix.dart';
import 'package:naked_ui/naked_ui.dart';

const _barrierColor = Color(0x66000000);
const _slideDuration = Duration(milliseconds: 200);

/// Shows a panel that slides in from the right, over the whole page.
///
/// It keeps the focus while it is open. Escape calls [onDismiss], and a click
/// outside does nothing, so that no input is lost by accident. Close it with
/// `Navigator.pop`. The future completes then.
Future<void> showSidePanel(
  BuildContext context, {
  required String semanticLabel,
  required VoidCallback onDismiss,
  required WidgetBuilder builder,
}) => showNakedDialog<void>(
  context: context,
  barrierColor: _barrierColor,
  barrierDismissible: false,
  transitionDuration: _slideDuration,
  // Doesn't move at all if the system asks for less motion.
  transitionBuilder: (_, animation, _, child) => SlideTransition(
    position: animation.drive(
      Tween(
        begin: const Offset(1, 0),
        end: Offset.zero,
      ).chain(CurveTween(curve: Curves.easeOutCubic)),
    ),
    child: child,
  ),
  builder: (context) => PopScope(
    canPop: false,
    onPopInvokedWithResult: (didPop, _) {
      if (!didPop) onDismiss();
    },
    child: Actions(
      // Flutter's default shortcut for Escape.
      actions: {
        DismissIntent: CallbackAction<DismissIntent>(
          onInvoke: (_) => onDismiss(),
        ),
      },
      child: NakedDialog(
        semanticLabel: semanticLabel,
        child: _SidePanel(child: builder(context)),
      ),
    ),
  ),
);

class _SidePanel extends StatelessWidget {
  const _SidePanel({required this.child});

  static const _width = 420.0;

  /// In a window that is narrower, the panel covers all of it.
  static const _minWideWindow = 600.0;

  static final _style = BoxStyler()
      .color($card())
      .border(.left(.color($softOutline())));

  final Widget child;

  @override
  Widget build(BuildContext context) {
    final window = MediaQuery.sizeOf(context).width;
    final scale = MediaQuery.textScalerOf(context).scale(1);
    final isWide = window >= _minWideWindow * scale;
    return Align(
      alignment: Alignment.centerRight,
      child: SizedBox(
        width: isWide ? _width * scale : window,
        height: double.infinity,
        // Texts need a style from above, which a dialog doesn't have.
        child: Material(
          type: MaterialType.transparency,
          child: Box(style: _style, child: child),
        ),
      ),
    );
  }
}

/// Asks the user before something that can't be undone. Completes with whether
/// they chose [action].
Future<bool> confirm(
  BuildContext context, {
  required String title,
  required String text,
  required String action,
}) async =>
    await showNakedAlertDialog<bool>(
      context: context,
      barrierColor: _barrierColor,
      semanticLabel: title,
      transitionDuration: _slideDuration,
      transitionBuilder: (_, animation, _, child) =>
          FadeTransition(opacity: animation, child: child),
      builder: (_) => _Confirmation(title: title, text: text, action: action),
    ) ??
    false;

class _Confirmation extends StatefulWidget {
  const _Confirmation({
    required this.title,
    required this.text,
    required this.action,
  });

  final String title;
  final String text;
  final String action;

  @override
  State<_Confirmation> createState() => _ConfirmationState();
}

class _ConfirmationState extends State<_Confirmation> {
  static const _maxWidth = 360.0;

  static final _style = BoxStyler()
      .color($card())
      .borderRadius(.circular(16))
      .border(.all(.color($softOutline())));

  // The harmless choice, so that Enter pressed too often deletes nothing.
  final _cancelFocusNode = FocusNode(debugLabel: 'Confirmation cancel');

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted) _cancelFocusNode.requestFocus();
    });
  }

  @override
  void dispose() {
    _cancelFocusNode.dispose();
    super.dispose();
  }

  void _close({required bool isConfirmed}) =>
      Navigator.of(context).pop(isConfirmed);

  @override
  Widget build(BuildContext context) {
    final scale = MediaQuery.textScalerOf(context).scale(1);
    final window = MediaQuery.sizeOf(context).width;
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: SizedBox(
          width: min(_maxWidth * scale, window),
          child: Material(
            type: MaterialType.transparency,
            child: Box(
              style: _style,
              child: SingleChildScrollView(
                padding: const EdgeInsets.all(24),
                child: _content(),
              ),
            ),
          ),
        ),
      ),
    );
  }

  Widget _content() {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      spacing: 16,
      children: [
        StyledText(
          widget.title,
          style: TextStyler().style($titleText.mix()).color($text()),
        ),
        StyledText(
          widget.text,
          style: TextStyler().style($bodyText.mix()).color($textMuted()),
        ),
        Wrap(
          spacing: 8,
          runSpacing: 8,
          children: [
            AppButton(
              label: 'Cancel',
              style: outlinedButtonStyle($text),
              focusNode: _cancelFocusNode,
              onPressed: () => _close(isConfirmed: false),
            ),
            AppButton(
              label: widget.action,
              style: outlinedButtonStyle($danger),
              onPressed: () => _close(isConfirmed: true),
            ),
          ],
        ),
      ],
    );
  }
}
