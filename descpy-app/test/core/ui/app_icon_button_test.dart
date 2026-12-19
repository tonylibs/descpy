import 'package:descpy_app/core/ui/app_icon_button.dart';
import 'package:descpy_app/core/ui/app_theme.dart';
import 'package:descpy_app/core/ui/tokens.dart';
import 'package:flutter/gestures.dart';
import 'package:flutter/semantics.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../../support/contrast.dart';
import '../../support/look.dart';

void main() {
  late int presses;
  final button = find.byType(AppIconButton);

  Future<void> pumpButton(WidgetTester tester, {bool isEnabled = true}) async {
    presses = 0;
    await tester.pumpWidget(
      MaterialApp(
        builder: (context, navigator) => AppTheme(child: navigator!),
        home: Center(
          child: AppIconButton(
            icon: Icons.refresh,
            tooltip: 'Refresh devices',
            onPressed: isEnabled ? () => presses++ : null,
          ),
        ),
      ),
    );
    await tester.pumpAndSettle();
  }

  SemanticsData semanticsOf(WidgetTester tester) =>
      tester.getSemantics(find.byIcon(Icons.refresh)).getSemanticsData();

  for (final duration in [
    const Duration(milliseconds: 50),
    kLongPressTimeout,
    const Duration(seconds: 2),
  ]) {
    testWidgets('presses once when released after $duration', (tester) async {
      await pumpButton(tester);
      final pointer = await tester.startGesture(
        tester.getCenter(button),
        kind: PointerDeviceKind.mouse,
      );
      // The frame that the app draws after each pointer down.
      await tester.pump();
      await tester.pump(duration);
      expect(presses, 0);

      await pointer.up();
      await tester.pumpAndSettle();

      expect(presses, 1);
    });

    testWidgets('does nothing when released elsewhere after $duration', (
      tester,
    ) async {
      await pumpButton(tester);
      final pointer = await tester.startGesture(
        tester.getCenter(button),
        kind: PointerDeviceKind.mouse,
      );
      await tester.pump();
      await tester.pump(duration);

      await pointer.moveTo(Offset.zero);
      await pointer.up();
      await tester.pumpAndSettle();

      expect(presses, 0);
    });
  }

  for (final key in [LogicalKeyboardKey.enter, LogicalKeyboardKey.space]) {
    testWidgets('presses with Tab and ${key.keyLabel}', (tester) async {
      await pumpButton(tester);

      await tester.sendKeyEvent(LogicalKeyboardKey.tab);
      await tester.sendKeyEvent(key);
      await tester.pumpAndSettle();

      expect(presses, 1);
    });
  }

  testWidgets('tells screen readers what it does', (tester) async {
    await pumpButton(tester);

    final data = semanticsOf(tester);
    expect(data.tooltip, 'Refresh devices');
    // Only once: Windows reads the label and the tooltip.
    expect(data.label, isEmpty);
    expect(data.flagsCollection.isButton, isTrue);
    expect(data.flagsCollection.isEnabled.toBoolOrNull(), isTrue);
    expect(data.hasAction(SemanticsAction.tap), isTrue);
    expect(data.hasAction(SemanticsAction.longPress), isFalse);
  });

  testWidgets('stays disabled and does nothing when held', (tester) async {
    await pumpButton(tester, isEnabled: false);
    final pointer = await tester.startGesture(
      tester.getCenter(button),
      kind: PointerDeviceKind.mouse,
    );
    await tester.pump();
    await tester.pump(const Duration(seconds: 2));
    await pointer.up();
    await tester.pumpAndSettle();

    final data = semanticsOf(tester);
    expect(data.flagsCollection.isEnabled.toBoolOrNull(), isFalse);
    expect(data.hasAction(SemanticsAction.tap), isFalse);
    expect(presses, 0);
  });

  testWidgets('shows its tooltip while the pointer is on it', (tester) async {
    await pumpButton(tester);
    expect(find.text('Refresh devices'), findsNothing);
    final mouse = await tester.createGesture(kind: PointerDeviceKind.mouse);
    await mouse.addPointer(location: Offset.zero);

    await mouse.moveTo(tester.getCenter(button));
    await tester.pumpAndSettle(const Duration(seconds: 1));
    expect(find.text('Refresh devices'), findsOneWidget);

    await mouse.moveTo(Offset.zero);
    await tester.pumpAndSettle(const Duration(seconds: 1));
    expect(find.text('Refresh devices'), findsNothing);
  });

  testWidgets('looks different when disabled', (tester) async {
    await pumpButton(tester);
    final normal = lookOf(tester, button);

    await pumpButton(tester, isEnabled: false);

    expect(lookOf(tester, button), differsFrom(normal));
  });

  testWidgets('reacts to the pointer', (tester) async {
    await pumpButton(tester);
    final normal = lookOf(tester, button);
    final size = tester.getSize(button);
    final mouse = await tester.createGesture(kind: PointerDeviceKind.mouse);
    await mouse.addPointer(location: Offset.zero);

    await mouse.moveTo(tester.getCenter(button));
    await tester.pumpAndSettle();
    final hovered = lookOf(tester, button);
    expect(hovered, differsFrom(normal));

    await mouse.down(tester.getCenter(button));
    await tester.pumpAndSettle();
    expect(lookOf(tester, button), differsFrom(normal));
    expect(lookOf(tester, button), differsFrom(hovered));
    expect(tester.getSize(button), size);

    await mouse.up();
    await mouse.moveTo(Offset.zero);
    await tester.pumpAndSettle(const Duration(seconds: 1));
    expect(lookOf(tester, button), looksLike(normal));
  });

  testWidgets('disabled button ignores the pointer', (tester) async {
    await pumpButton(tester, isEnabled: false);
    final disabled = lookOf(tester, button);
    final mouse = await tester.createGesture(kind: PointerDeviceKind.mouse);
    await mouse.addPointer(location: Offset.zero);

    await mouse.moveTo(tester.getCenter(button));
    await tester.pumpAndSettle();

    expect(lookOf(tester, button), looksLike(disabled));
  });

  testWidgets('shows keyboard focus without moving', (tester) async {
    await pumpButton(tester);
    final normal = lookOf(tester, button);
    final size = tester.getSize(button);

    await tester.sendKeyEvent(LogicalKeyboardKey.tab);
    await tester.pumpAndSettle();
    expect(lookOf(tester, button), differsFrom(normal));
    expect(tester.getSize(button), size);

    FocusManager.instance.primaryFocus!.unfocus();
    await tester.pumpAndSettle(const Duration(seconds: 1));
    expect(lookOf(tester, button), looksLike(normal));
  });

  for (final brightness in Brightness.values) {
    testWidgets('tooltip text is readable in ${brightness.name} mode', (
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

      expect(
        contrastRatio($onTooltip.resolve(context), $tooltip.resolve(context)),
        greaterThanOrEqualTo(4.5),
      );
    });
  }
}
