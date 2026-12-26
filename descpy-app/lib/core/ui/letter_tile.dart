import 'package:descpy_app/core/ui/button_styles.dart';
import 'package:descpy_app/core/ui/click_of_any_length.dart';
import 'package:descpy_app/core/ui/tokens.dart';
import 'package:flutter/services.dart';
import 'package:flutter/widgets.dart';
import 'package:material_ui/material_ui.dart' show Icons;
import 'package:naked_ui/naked_ui.dart';
import 'package:remix/remix.dart';

/// A button that shows the first character of [name] on a color, with [name]
/// below it.
///
/// It fills the room it gets, which has to be [heightOf] high.
class LetterTile extends StatelessWidget {
  const LetterTile({
    required this.name,
    required this.colorKey,
    required this.onPressed,
    this.onMenu,
    this.focusNode,
    this.isBusy = false,
    this.isAsleep = false,
    this.iconBytes,
    super.key,
  });

  static const _cornerRadius = 12.0;
  static const _padding = 8.0;
  static const _badgeSize = 56.0;
  static const _gap = 8.0;
  static const _nameLines = 2;

  static final _tileStyle = BoxStyler()
      .width(double.infinity)
      .padding(.all(_padding))
      .borderRadius(.circular(_cornerRadius))
      .onHovered(BoxStyler().color($text().withValues(alpha: 0.08)))
      .onPressed(BoxStyler().color($text().withValues(alpha: 0.16)))
      .onDisabled(BoxStyler().color($text().withValues(alpha: 0)))
      .onFocusVisible(
        BoxStyler().foregroundDecoration(focusOutline($text(), _cornerRadius)),
      );
  static final _nameStyle = TextStyler()
      .style($smallText.mix())
      .color($text())
      .textAlign(.center)
      .maxLines(_nameLines)
      .overflow(.ellipsis)
      .onDisabled(TextStyler().color($text().withValues(alpha: 0.38)));

  /// The height of a tile with a name of two lines, at the current text size.
  static double heightOf(BuildContext context) {
    final style = $smallText.resolve(context);
    final lineHeight =
        MediaQuery.textScalerOf(context).scale(style.fontSize!) * style.height!;
    return 2 * _padding +
        _badgeSize +
        _gap +
        (_nameLines * lineHeight).ceilToDouble();
  }

  /// The index in [$letterTileColors] for [key], the same on every run.
  static int colorIndexOf(String key) =>
      key.codeUnits.fold(0, (sum, unit) => sum + unit) %
      $letterTileColors.length;

  final String name;

  /// Tiles with the same key have the same color.
  final String colorKey;

  /// Null disables the tile.
  final VoidCallback? onPressed;

  /// Asks for a menu at this place in the tile: with a right-click, the context
  /// menu key or Shift+F10. Never called while the tile is busy or disabled.
  final ValueChanged<Offset>? onMenu;

  /// Gives the tile the focus from outside.
  final FocusNode? focusNode;

  /// Shows a spinner instead of the letter, and ignores activation. The tile
  /// stays enabled, so that it keeps the keyboard focus.
  final bool isBusy;

  /// Optional installed launcher icon; sleeping/opening states take precedence.
  final Uint8List? iconBytes;

  /// Shows a moon instead of the letter.
  final bool isAsleep;

  @override
  Widget build(BuildContext context) {
    final onPressed = this.onPressed;
    final action = onPressed == null || !isBusy ? onPressed : _ignore;
    final onMenu = onPressed == null || isBusy ? null : this.onMenu;
    return _MenuRequests(onMenu: onMenu, child: _button(action));
  }

  Widget _button(VoidCallback? action) {
    return ClickOfAnyLength(
      onPressed: action,
      builder: (onLongPress) => NakedButton(
        onPressed: action,
        onLongPress: onLongPress,
        focusNode: focusNode,
        semanticLabel: isAsleep ? '$name, asleep' : name,
        semanticHint: isBusy ? 'Opening' : null,
        builder: (context, _, _) => StyleBuilder<BoxSpec>(
          style: _tileStyle,
          controller: NakedButtonState.controllerOf(context),
          builder: (context, spec) => Box(
            styleSpec: StyleSpec(spec: spec),
            child: Column(
              children: [
                _badge(),
                const SizedBox(height: _gap),
                Flexible(child: StyledText(name, style: _nameStyle)),
              ],
            ),
          ),
        ),
      ),
    );
  }

  static void _ignore() {}

  Widget _badge() {
    final (:tile, :letter) = $letterTileColors[colorIndexOf(colorKey)];
    final png = iconBytes;
    if (png != null && !isBusy && !isAsleep) {
      return Image.memory(
        png,
        width: _badgeSize,
        height: _badgeSize,
        fit: BoxFit.contain,
        excludeFromSemantics: true,
        frameBuilder: (_, image, frame, _) =>
            frame == null ? _letterBadge(tile(), letter()) : image,
        errorBuilder: (_, _, _) => _letterBadge(tile(), letter()),
      );
    }
    return _letterBadge(tile(), letter());
  }

  Widget _letterBadge(Color tile, Color letter) {
    return Box(
      style: BoxStyler()
          .size(_badgeSize, _badgeSize)
          .alignment(.center)
          .color(tile)
          .borderRadius(.circular(16))
          .onDisabled(BoxStyler().color($text().withValues(alpha: 0.08))),
      child: _symbol(letter),
    );
  }

  Widget _symbol(Color color) {
    final disabledColor = $text().withValues(alpha: 0.38);
    if (isBusy) {
      return RemixSpinner(
        style: SpinnerStyler().size(24).indicatorColor(color),
      );
    }
    if (isAsleep) {
      return StyledIcon(
        icon: Icons.bedtime,
        style: IconStyler()
            .size(28)
            .color(color)
            .onDisabled(IconStyler().color(disabledColor)),
      );
    }
    // The badge doesn't grow with the text size, but the name does.
    return MediaQuery.withNoTextScaling(
      child: StyledText(
        _firstCharacter,
        style: TextStyler()
            .style($headingText.mix())
            .color(color)
            .onDisabled(TextStyler().color(disabledColor)),
      ),
    );
  }

  /// A whole emoji or letter, however many code units it has.
  String get _firstCharacter =>
      name.characters.isEmpty ? '' : name.characters.first.toUpperCase();
}

/// Reports a right-click on [child], and the keys for a menu while it has the
/// focus.
class _MenuRequests extends StatelessWidget {
  const _MenuRequests({required this.onMenu, required this.child});

  /// Null while there is no menu.
  final ValueChanged<Offset>? onMenu;
  final Widget child;

  @override
  Widget build(BuildContext context) {
    final onMenu = this.onMenu;
    void openAtCenter() => onMenu?.call(context.size!.center(Offset.zero));
    return CallbackShortcuts(
      bindings: {
        if (onMenu != null) ...{
          const SingleActivator(LogicalKeyboardKey.contextMenu): openAtCenter,
          const SingleActivator(LogicalKeyboardKey.f10, shift: true):
              openAtCenter,
        },
      },
      child: GestureDetector(
        // A screen reader user has the keys.
        excludeFromSemantics: true,
        onSecondaryTapUp: onMenu == null
            ? null
            : (details) => onMenu(details.localPosition),
        child: child,
      ),
    );
  }
}
