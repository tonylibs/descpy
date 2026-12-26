import 'package:descpy_app/core/ui/app_popup.dart';
import 'package:descpy_app/core/ui/button_styles.dart';
import 'package:descpy_app/core/ui/click_of_any_length.dart';
import 'package:descpy_app/core/ui/tokens.dart';
import 'package:flutter/widgets.dart';
import 'package:material_ui/material_ui.dart' show Icons;
import 'package:mix/mix.dart';
import 'package:naked_ui/naked_ui.dart';

/// A button that shows the current choice and opens an [AppPopup] below it.
///
/// Not a `RemixSelect`: that one ignores a click held for half a second or
/// longer, also on its options, and has no room for a second control in a row.
class AppDropdown extends StatefulWidget {
  const AppDropdown({
    required this.label,
    required this.value,
    required this.popupBuilder,
    this.popupWidth = 280,
    this.initialFocusNode,
    this.isEnabled = true,
    super.key,
  });

  static const _cornerRadius = 8.0;

  static final _style = BoxStyler()
      .minHeight(40)
      .padding(.symmetric(horizontal: 12, vertical: $spaceSmall()))
      .borderRadius(.circular(_cornerRadius))
      .border(.all(.color($outline())))
      .onHovered(BoxStyler().color($text().withValues(alpha: 0.06)))
      .onPressed(BoxStyler().color($text().withValues(alpha: 0.12)))
      .onDisabled(
        BoxStyler().border(.all(.color($text().withValues(alpha: 0.12)))),
      )
      .onFocusVisible(
        BoxStyler().foregroundDecoration(focusOutline($text(), _cornerRadius)),
      );
  static final _valueStyle = TextStyler()
      .style($bodyText.mix())
      .color($text())
      .maxLines(1)
      .overflow(.ellipsis)
      .onDisabled(TextStyler().color($text().withValues(alpha: 0.38)));
  static final _iconStyle = IconStyler()
      .size(20)
      .color($textMuted())
      .onDisabled(IconStyler().color($text().withValues(alpha: 0.38)));

  /// The name for screen readers. Show it next to the button.
  final String label;

  /// The text of the current choice.
  final String value;

  /// The content of the popup, which calls `close` once something is chosen.
  final Widget Function(BuildContext context, VoidCallback close) popupBuilder;

  final double popupWidth;

  /// The control in the popup that has the focus at first.
  final FocusNode? initialFocusNode;

  final bool isEnabled;

  @override
  State<AppDropdown> createState() => _AppDropdownState();
}

class _AppDropdownState extends State<AppDropdown> {
  final _controller = MenuController();
  final _focusNode = FocusNode(debugLabel: 'AppDropdown');

  @override
  void dispose() {
    _focusNode.dispose();
    super.dispose();
  }

  void _toggle() =>
      _controller.isOpen ? _controller.close() : _controller.open();

  @override
  Widget build(BuildContext context) {
    final onPressed = widget.isEnabled ? _toggle : null;
    return AppPopup(
      controller: _controller,
      width: widget.popupWidth,
      triggerFocusNode: _focusNode,
      initialFocusNode: widget.initialFocusNode,
      // Screen readers are told whether it is open.
      onToggle: () {
        if (mounted) setState(() {});
      },
      contentBuilder: (context) =>
          widget.popupBuilder(context, _controller.close),
      child: MergeSemantics(
        child: Semantics(
          label: widget.label,
          value: widget.value,
          expanded: _controller.isOpen,
          child: ClickOfAnyLength(
            onPressed: onPressed,
            builder: (onLongPress) => NakedButton(
              onPressed: onPressed,
              onLongPress: onLongPress,
              focusNode: _focusNode,
              builder: (context, _, _) => StyleBuilder<BoxSpec>(
                style: AppDropdown._style,
                controller: NakedButtonState.controllerOf(context),
                builder: (context, spec) => Box(
                  styleSpec: StyleSpec(spec: spec),
                  child: _content(),
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }

  Widget _content() {
    return ExcludeSemantics(
      child: Row(
        mainAxisSize: MainAxisSize.min,
        spacing: 8,
        children: [
          Flexible(
            child: StyledText(widget.value, style: AppDropdown._valueStyle),
          ),
          StyledIcon(
            icon: Icons.arrow_drop_down,
            style: AppDropdown._iconStyle,
          ),
        ],
      ),
    );
  }
}

/// A dropdown for choosing one of a few values.
class AppSelect<T> extends StatefulWidget {
  const AppSelect({
    required this.label,
    required this.choices,
    required this.value,
    required this.onChanged,
    super.key,
  });

  /// The name for screen readers. Show it next to the control.
  final String label;

  /// The text of each value, in the order to show them.
  final Map<T, String> choices;

  final T value;

  /// Null disables the control.
  final ValueChanged<T>? onChanged;

  @override
  State<AppSelect<T>> createState() => _AppSelectState<T>();
}

class _AppSelectState<T> extends State<AppSelect<T>> {
  final _chosenFocusNode = FocusNode(debugLabel: 'AppSelect choice');

  @override
  void dispose() {
    _chosenFocusNode.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return AppDropdown(
      label: widget.label,
      value: widget.choices[widget.value] ?? '',
      isEnabled: widget.onChanged != null,
      initialFocusNode: _chosenFocusNode,
      popupBuilder: (context, close) => Column(
        spacing: 4,
        children: [
          for (final MapEntry(key: value, value: text)
              in widget.choices.entries)
            PopupChoice(
              label: text,
              isSelected: value == widget.value,
              focusNode: value == widget.value ? _chosenFocusNode : null,
              onSelect: () {
                close();
                if (value != widget.value) widget.onChanged?.call(value);
              },
            ),
        ],
      ),
    );
  }
}
