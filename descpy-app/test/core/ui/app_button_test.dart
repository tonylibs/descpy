import 'package:descpy_app/core/ui/app_button.dart';
import 'package:descpy_app/core/ui/app_theme.dart';
import 'package:descpy_app/core/ui/button_styles.dart';
import 'package:flutter/gestures.dart';
import 'package:flutter/semantics.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

void main() {
  late int presses;

  Future<TestGesture> holdButton(
    WidgetTester tester,
    Duration duration, {
    bool isEnabled = true,
  }) async {
    presses = 0;
    await tester.pumpWidget(
      MaterialApp(
        home: AppTheme(
          child: Center(
            child: AppButton(
              label: 'Go',
              style: primaryButtonStyle,
              onPressed: isEnabled ? () => presses++ : null,
            ),
          ),
        ),
      ),
    );
    final pointer = await tester.startGesture(
      tester.getCenter(find.text('Go')),
      kind: PointerDeviceKind.mouse,
    );
    // The frame that the app draws after each pointer down.
    await tester.pump();
    await tester.pump(duration);
    return pointer;
  }

  for (final duration in [
    const Duration(milliseconds: 50),
    kLongPressTimeout,
    const Duration(seconds: 2),
  ]) {
    testWidgets('presses once when released after $duration', (tester) async {
      final pointer = await holdButton(tester, duration);
      expect(presses, 0);

      await pointer.up();
      await tester.pumpAndSettle();

      expect(presses, 1);
    });

    testWidgets('does nothing when released elsewhere after $duration', (
      tester,
    ) async {
      final pointer = await holdButton(tester, duration);

      await pointer.moveTo(Offset.zero);
      await pointer.up();
      await tester.pumpAndSettle();

      expect(presses, 0);
    });
  }

  testWidgets('offers screen readers no long press', (tester) async {
    await tester.pumpWidget(
      MaterialApp(
        home: AppTheme(
          child: Center(
            child: AppButton(
              label: 'Go',
              style: primaryButtonStyle,
              onPressed: () {},
            ),
          ),
        ),
      ),
    );

    final semantics = tester.getSemantics(find.text('Go')).getSemanticsData();
    expect(semantics.hasAction(SemanticsAction.tap), isTrue);
    expect(semantics.hasAction(SemanticsAction.longPress), isFalse);
  });

  testWidgets('stays disabled and does nothing when held', (tester) async {
    final pointer = await holdButton(
      tester,
      const Duration(seconds: 2),
      isEnabled: false,
    );
    await pointer.up();
    await tester.pumpAndSettle();

    final semantics = tester.getSemantics(find.text('Go')).getSemanticsData();
    expect(semantics.flagsCollection.isEnabled.toBoolOrNull(), isFalse);
    expect(semantics.hasAction(SemanticsAction.longPress), isFalse);
    expect(presses, 0);
  });
}
