import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

/// Everything that can tell one state of a control from another: its boxes'
/// decorations and its icons' colors.
typedef Look = (Set<Decoration>, Set<Color?>);

Look lookOf(WidgetTester tester, Finder control) => (
  tester
      .widgetList<DecoratedBox>(
        find.descendant(of: control, matching: find.byType(DecoratedBox)),
      )
      .map((box) => box.decoration)
      .toSet(),
  tester
      .widgetList<Icon>(
        find.descendant(of: control, matching: find.byType(Icon)),
      )
      .map((icon) => icon.color)
      .toSet(),
);

bool _isSame(Look a, Look b) =>
    a.$1.length == b.$1.length &&
    a.$1.containsAll(b.$1) &&
    a.$2.length == b.$2.length &&
    a.$2.containsAll(b.$2);

Matcher looksLike(Look look) =>
    predicate<Look>((other) => _isSame(other, look), 'looks like $look');

Matcher differsFrom(Look look) => isNot(looksLike(look));
