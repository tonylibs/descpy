import 'package:descpy_app/core/ui/app_button.dart';
import 'package:descpy_app/core/ui/app_theme.dart';
import 'package:descpy_app/core/ui/button_styles.dart';
import 'package:descpy_app/core/ui/tokens.dart';
import 'package:flutter/gestures.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:remix/remix.dart';

import '../../support/contrast.dart';

final styles = {
  'primary': primaryButtonStyle,
  'outlined': outlinedButtonStyle($accent),
};

Future<void> pumpButton(
  WidgetTester tester,
  ButtonStyler style, {
  bool isEnabled = true,
}) async {
  await tester.pumpWidget(
    MaterialApp(
      builder: (context, navigator) => AppTheme(child: navigator!),
      home: Center(
        child: AppButton(
          label: 'Go',
          onPressed: isEnabled ? () {} : null,
          style: style,
        ),
      ),
    ),
  );
  await tester.pumpAndSettle();
}

/// Everything that can tell one button state from another.
(Set<Decoration>, Color?) lookOf(WidgetTester tester) => (
  tester
      .widgetList<DecoratedBox>(
        find.descendant(
          of: find.byType(AppButton),
          matching: find.byType(DecoratedBox),
        ),
      )
      .map((box) => box.decoration)
      .toSet(),
  tester.widget<Text>(find.text('Go')).style?.color,
);

Matcher differsFrom((Set<Decoration>, Color?) look) => isNot(
  predicate<(Set<Decoration>, Color?)>(
    (other) =>
        other.$2 == look.$2 &&
        other.$1.length == look.$1.length &&
        other.$1.containsAll(look.$1),
    'looks the same as $look',
  ),
);

void main() {
  for (final MapEntry(key: name, value: style) in styles.entries) {
    testWidgets('$name button looks different when disabled', (tester) async {
      await pumpButton(tester, style);
      final normal = lookOf(tester);

      await pumpButton(tester, style, isEnabled: false);

      expect(lookOf(tester), differsFrom(normal));
    });

    testWidgets('$name button reacts to the pointer', (tester) async {
      await pumpButton(tester, style);
      final normal = lookOf(tester);
      final size = tester.getSize(find.byType(AppButton));
      final mouse = await tester.createGesture(kind: PointerDeviceKind.mouse);
      await mouse.addPointer(location: Offset.zero);

      await mouse.moveTo(tester.getCenter(find.text('Go')));
      await tester.pumpAndSettle();
      final hovered = lookOf(tester);
      expect(hovered, differsFrom(normal));

      await mouse.down(tester.getCenter(find.text('Go')));
      await tester.pumpAndSettle();
      expect(lookOf(tester), differsFrom(normal));
      expect(lookOf(tester), differsFrom(hovered));
      expect(tester.getSize(find.byType(AppButton)), size);

      // The click has focused the button, but not from the keyboard.
      await mouse.up();
      await mouse.moveTo(Offset.zero);
      await tester.pumpAndSettle();
      expect(lookOf(tester), isNot(differsFrom(normal)));
    });

    testWidgets('disabled $name button ignores the pointer', (tester) async {
      await pumpButton(tester, style, isEnabled: false);
      final disabled = lookOf(tester);
      final mouse = await tester.createGesture(kind: PointerDeviceKind.mouse);
      await mouse.addPointer(location: Offset.zero);

      await mouse.moveTo(tester.getCenter(find.text('Go')));
      await tester.pumpAndSettle();

      expect(lookOf(tester), isNot(differsFrom(disabled)));
    });

    testWidgets('$name button shows keyboard focus without moving', (
      tester,
    ) async {
      await pumpButton(tester, style);
      final normal = lookOf(tester);
      final size = tester.getSize(find.byType(AppButton));

      await tester.sendKeyEvent(LogicalKeyboardKey.tab);
      await tester.pumpAndSettle();
      expect(lookOf(tester), differsFrom(normal));
      expect(tester.getSize(find.byType(AppButton)), size);

      FocusManager.instance.primaryFocus!.unfocus();
      await tester.pumpAndSettle();
      expect(lookOf(tester), isNot(differsFrom(normal)));
    });
  }

  for (final brightness in Brightness.values) {
    testWidgets('focus outlines stand out in ${brightness.name} mode', (
      tester,
    ) async {
      late BuildContext context;
      await tester.pumpWidget(
        Theme(
          data: AppTheme.materialTheme(brightness),
          child: AppTheme(
            child: Builder(
              builder: (inner) {
                context = inner;
                return const SizedBox();
              },
            ),
          ),
        ),
      );
      final page = Theme.of(context).scaffoldBackgroundColor;
      final banner = $issueContainer.resolve(context);

      // Each button's outline color, and what surrounds that button.
      for (final (outline, surface) in [
        ($text, page),
        ($accent, page),
        ($onIssueContainer, banner),
      ]) {
        expect(
          contrastRatio(outline.resolve(context), surface),
          greaterThanOrEqualTo(3),
          reason: outline.name,
        );
      }
    });
  }
}
