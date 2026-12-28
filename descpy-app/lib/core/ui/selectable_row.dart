import 'package:descpy_app/core/ui/button_styles.dart';
import 'package:descpy_app/core/ui/click_of_any_length.dart';
import 'package:descpy_app/core/ui/tokens.dart';
import 'package:flutter/widgets.dart';
import 'package:mix/mix.dart';
import 'package:naked_ui/naked_ui.dart';

/// A row of a list in which the user picks one entry.
///
/// Screen readers get one node for the row, which says whether it is
/// selected, and is a button only when it can be selected. Controls in [child]
/// keep their own nodes.
class SelectableRow extends StatefulWidget {
  const SelectableRow({
    required this.isSelected,
    required this.onSelect,
    required this.child,
    this.focusNode,
    super.key,
  });

  static const _cornerRadius = 12.0;
  static const _borderWidth = 1.0;

  // The border is always there, so that selecting doesn't change the size.
  static final _style = _surface(
    fill: $card(),
    border: $accent().withValues(alpha: 0),
  );
  static final _selectedStyle = _surface(
    fill: $selectedCard(),
    border: $accent(),
  );

  /// Tints the row under its content while the pointer is on it.
  static final _stateLayerStyle = BoxStyler()
      .width(double.infinity)
      .padding(.symmetric(horizontal: $spaceMedium(), vertical: 12))
      .borderRadius(.circular(_cornerRadius - _borderWidth))
      .onHovered(BoxStyler().color($text().withValues(alpha: 0.06)))
      .onPressed(BoxStyler().color($text().withValues(alpha: 0.12)));

  static BoxStyler _surface({required Color fill, required Color border}) =>
      BoxStyler()
          .width(double.infinity)
          .color(fill)
          .borderRadius(.circular(_cornerRadius))
          .border(.all(.color(border).width(_borderWidth)))
          // Always there, so that showing the outline doesn't rebuild the
          // content, which would take the focus from a control in it.
          // Not a token with alpha 0: Mix would keep that alpha for the focus color.
          .foregroundDecoration(
            focusOutline(const Color(0x00000000), _cornerRadius),
          )
          .onDisabled(
            BoxStyler()
                .color($card().withValues(alpha: 0))
                .border(.all(.color($softOutline()))),
          )
          .onFocusVisible(
            BoxStyler().foregroundDecoration(
              focusOutline($text(), _cornerRadius),
            ),
          );

  final bool isSelected;

  /// Null when the row can't be selected.
  final VoidCallback? onSelect;

  final Widget child;

  /// Gives the row the focus from outside.
  final FocusNode? focusNode;

  @override
  State<SelectableRow> createState() => _SelectableRowState();
}

class _SelectableRowState extends State<SelectableRow> {
  final _ownFocusNode = FocusNode(debugLabel: 'SelectableRow');

  FocusNode get _focusNode => widget.focusNode ?? _ownFocusNode;

  @override
  void dispose() {
    _ownFocusNode.dispose();
    super.dispose();
  }

  Widget _row(Set<WidgetState> states, Widget content) {
    // Mix reads the states from here, as it would from a controller.
    return FocusVisibilityScope(
      child: WidgetStateProvider(
        states: states,
        child: Box(
          style: widget.isSelected
              ? SelectableRow._selectedStyle
              : SelectableRow._style,
          child: Box(style: SelectableRow._stateLayerStyle, child: content),
        ),
      ),
    );
  }

  /// The button's states, but focused only while the row itself has focus.
  /// Naked UI also counts focus on a button in the row.
  Set<WidgetState> _buttonStates(WidgetStatesController controller) => {
    ...controller.value.difference({WidgetState.focused}),
    if (_focusNode.hasPrimaryFocus) WidgetState.focused,
  };

  @override
  Widget build(BuildContext context) {
    final onSelect = widget.onSelect;
    if (onSelect == null) {
      return Semantics(
        container: true,
        selected: widget.isSelected,
        child: _row({WidgetState.disabled}, widget.child),
      );
    }
    // Inside the button, so that it joins the button's node.
    final content = Semantics(selected: widget.isSelected, child: widget.child);
    return ClickOfAnyLength(
      onPressed: onSelect,
      builder: (onLongPress) => NakedButton(
        onPressed: onSelect,
        onLongPress: onLongPress,
        focusNode: _focusNode,
        child: content,
        builder: (context, _, content) {
          final controller = NakedButtonState.controllerOf(context);
          return ListenableBuilder(
            // The focus manager reports each move of the primary focus.
            listenable: Listenable.merge([controller, FocusManager.instance]),
            builder: (context, _) => _row(_buttonStates(controller), content!),
          );
        },
      ),
    );
  }
}
