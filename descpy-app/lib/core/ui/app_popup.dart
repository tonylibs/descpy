import 'package:descpy_app/core/ui/selectable_row.dart';
import 'package:descpy_app/core/ui/tokens.dart';
import 'package:flutter/widgets.dart';
import 'package:material_ui/material_ui.dart' show Icons;
import 'package:mix/mix.dart';
import 'package:naked_ui/naked_ui.dart';

/// A panel that floats next to [child] while [controller] is open.
///
/// Escape and a click outside close it. The arrow keys and Tab move through its
/// controls. It scrolls if its content is higher than the window.
class AppPopup extends StatelessWidget {
  const AppPopup({
    required this.controller,
    required this.width,
    required this.contentBuilder,
    required this.child,
    this.anchorKey,
    this.triggerFocusNode,
    this.initialFocusNode,
    this.onToggle,
    super.key,
  });

  static const _positioning = OverlayPositionConfig(
    sideOffset: 4,
    collisionPadding: EdgeInsets.all(8),
  );

  static final _style = BoxStyler()
      .color($card())
      .borderRadius(.circular(16))
      .border(.all(.color($outline())))
      .shadow(
        .color(const Color(0x40000000)).offset(x: 0, y: 4).blurRadius(16),
      );

  final MenuController controller;

  /// The width at the normal text size. It grows with the text, up to the window.
  final double width;

  final WidgetBuilder contentBuilder;

  /// Opens and closes the popup with [controller].
  final Widget child;

  /// Where to show the popup, if not at [child].
  final GlobalKey? anchorKey;

  /// The control in [child] that gets the focus back.
  final FocusNode? triggerFocusNode;

  /// The control that has the focus at first.
  final FocusNode? initialFocusNode;

  /// Called after the popup opened or closed.
  final VoidCallback? onToggle;

  @override
  Widget build(BuildContext context) {
    final scale = MediaQuery.textScalerOf(context).scale(1);
    return NakedPopover(
      controller: controller,
      openOnTap: false,
      anchorKey: anchorKey,
      triggerFocusNode: triggerFocusNode,
      initialFocusNode: initialFocusNode,
      constrainToAvailableSpace: true,
      positioning: _positioning,
      onOpen: onToggle,
      onClose: onToggle,
      popoverBuilder: (context, _) => SizedBox(
        width: width * scale,
        child: Box(
          style: _style,
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(8),
            child: contentBuilder(context),
          ),
        ),
      ),
      child: child,
    );
  }
}

/// One of the things to choose from in an [AppPopup].
class PopupChoice extends StatelessWidget {
  const PopupChoice({
    required this.label,
    required this.onSelect,
    this.isSelected,
    this.focusNode,
    super.key,
  });

  static final _labelStyle = TextStyler().style($bodyText.mix()).color($text());

  final String label;
  final VoidCallback onSelect;

  /// Whether it is the current choice. Null if there is none to show.
  final bool? isSelected;

  final FocusNode? focusNode;

  @override
  Widget build(BuildContext context) {
    final isSelected = this.isSelected;
    return SelectableRow(
      isSelected: isSelected ?? false,
      focusNode: focusNode,
      onSelect: onSelect,
      child: Row(
        spacing: 8,
        children: [
          Expanded(child: StyledText(label, style: _labelStyle)),
          if (isSelected != null)
            // Always takes its room, so that all labels have the same width.
            Visibility.maintain(
              visible: isSelected,
              child: StyledIcon(
                icon: Icons.check,
                style: IconStyler().size(20).color($accent()),
              ),
            ),
        ],
      ),
    );
  }
}
