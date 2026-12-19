import 'package:descpy_app/core/ui/app_button.dart';
import 'package:descpy_app/core/ui/app_theme.dart';
import 'package:descpy_app/core/ui/button_styles.dart';
import 'package:descpy_app/core/ui/selectable_row.dart';
import 'package:descpy_app/core/ui/tokens.dart';
import 'package:flutter/gestures.dart';
import 'package:flutter/semantics.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../../support/look.dart';

void main() {
  late int selects;
  late int actions;
  final row = find.byType(SelectableRow);

  Future<void> pumpRow(
    WidgetTester tester, {
    bool isSelected = false,
    bool canSelect = true,
  }) async {
    selects = 0;
    actions = 0;
    await tester.pumpWidget(
      MaterialApp(
        builder: (context, navigator) => AppTheme(child: navigator!),
        home: Center(
          child: SizedBox(
            width: 400,
            child: SelectableRow(
              isSelected: isSelected,
              onSelect: canSelect ? () => selects++ : null,
              child: Row(
                children: [
                  const Expanded(child: Text('Pixel 8')),
                  AppButton(
                    label: 'Mirror',
                    style: outlinedButtonStyle($accent),
                    onPressed: () => actions++,
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
    await tester.pumpAndSettle();
  }

  SemanticsData rowSemantics(WidgetTester tester) =>
      tester.getSemantics(find.text('Pixel 8')).getSemanticsData();

  group('selecting', () {
    for (final duration in [
      const Duration(milliseconds: 50),
      kLongPressTimeout,
      const Duration(seconds: 2),
    ]) {
      testWidgets('selects once when released after $duration', (tester) async {
        await pumpRow(tester);
        final pointer = await tester.startGesture(
          tester.getCenter(find.text('Pixel 8')),
          kind: PointerDeviceKind.mouse,
        );
        // The frame that the app draws after each pointer down.
        await tester.pump();
        await tester.pump(duration);
        expect(selects, 0);

        await pointer.up();
        await tester.pumpAndSettle();

        expect(selects, 1);
      });

      testWidgets('does not select when released elsewhere after $duration', (
        tester,
      ) async {
        await pumpRow(tester);
        final pointer = await tester.startGesture(
          tester.getCenter(find.text('Pixel 8')),
          kind: PointerDeviceKind.mouse,
        );
        await tester.pump();
        await tester.pump(duration);

        await pointer.moveTo(Offset.zero);
        await pointer.up();
        await tester.pumpAndSettle();

        expect(selects, 0);
      });

      testWidgets('a click on its button after $duration does not select', (
        tester,
      ) async {
        await pumpRow(tester);
        final pointer = await tester.startGesture(
          tester.getCenter(find.text('Mirror')),
          kind: PointerDeviceKind.mouse,
        );
        await tester.pump();
        await tester.pump(duration);

        await pointer.up();
        await tester.pumpAndSettle();

        expect(actions, 1);
        expect(selects, 0);
      });
    }

    for (final key in [LogicalKeyboardKey.enter, LogicalKeyboardKey.space]) {
      testWidgets('selects with Tab and ${key.keyLabel}', (tester) async {
        await pumpRow(tester);

        await tester.sendKeyEvent(LogicalKeyboardKey.tab);
        await tester.sendKeyEvent(key);
        await tester.pumpAndSettle();

        expect(selects, 1);
        expect(actions, 0);
      });
    }

    testWidgets('cannot be selected or focused when not selectable', (
      tester,
    ) async {
      await pumpRow(tester, canSelect: false);

      await tester.tap(find.text('Pixel 8'));
      await tester.pumpAndSettle();
      expect(selects, 0);

      // Tab goes straight to its button.
      await tester.sendKeyEvent(LogicalKeyboardKey.tab);
      await tester.sendKeyEvent(LogicalKeyboardKey.enter);
      await tester.pumpAndSettle();
      expect(actions, 1);
    });
  });

  group('screen readers', () {
    for (final isSelected in [false, true]) {
      testWidgets('get a button that is ${isSelected ? '' : 'not '}selected', (
        tester,
      ) async {
        await pumpRow(tester, isSelected: isSelected);

        expect(
          tester.getSemantics(find.text('Pixel 8')),
          isSemantics(
            label: 'Pixel 8',
            isSelected: isSelected,
            isButton: true,
            hasEnabledState: true,
            isEnabled: true,
            isFocusable: true,
            hasTapAction: true,
            hasFocusAction: true,
            hasLongPressAction: false,
          ),
        );
      });
    }

    testWidgets('get no button when it cannot be selected', (tester) async {
      await pumpRow(tester, isSelected: true, canSelect: false);

      final data = rowSemantics(tester);
      expect(data.label, 'Pixel 8');
      expect(data.flagsCollection.isSelected.toBoolOrNull(), isTrue);
      expect(data.flagsCollection.isButton, isFalse);
      expect(data.hasAction(SemanticsAction.tap), isFalse);
    });

    testWidgets('get its button separately', (tester) async {
      await pumpRow(tester);

      final button = tester.getSemantics(find.text('Mirror'));
      expect(button.label, 'Mirror');
      expect(button.id, isNot(tester.getSemantics(find.text('Pixel 8')).id));
    });
  });

  group('look', () {
    testWidgets('differs when selected or not selectable', (tester) async {
      await pumpRow(tester);
      final normal = lookOf(tester, row);

      await pumpRow(tester, isSelected: true);
      final selected = lookOf(tester, row);
      expect(selected, differsFrom(normal));

      await pumpRow(tester, canSelect: false);
      expect(lookOf(tester, row), differsFrom(normal));
      expect(lookOf(tester, row), differsFrom(selected));
    });

    for (final isSelected in [false, true]) {
      testWidgets('reacts to the pointer when selected is $isSelected', (
        tester,
      ) async {
        await pumpRow(tester, isSelected: isSelected);
        final normal = lookOf(tester, row);
        final size = tester.getSize(row);
        final mouse = await tester.createGesture(kind: PointerDeviceKind.mouse);
        await mouse.addPointer(location: Offset.zero);

        await mouse.moveTo(tester.getCenter(find.text('Pixel 8')));
        await tester.pumpAndSettle();
        final hovered = lookOf(tester, row);
        expect(hovered, differsFrom(normal));

        await mouse.down(tester.getCenter(find.text('Pixel 8')));
        await tester.pumpAndSettle();
        expect(lookOf(tester, row), differsFrom(normal));
        expect(lookOf(tester, row), differsFrom(hovered));
        expect(tester.getSize(row), size);

        await mouse.up();
        await mouse.moveTo(Offset.zero);
        await tester.pumpAndSettle();
        expect(lookOf(tester, row), looksLike(normal));
      });
    }

    testWidgets('ignores the pointer when not selectable', (tester) async {
      await pumpRow(tester, canSelect: false);
      final disabled = lookOf(tester, row);
      final mouse = await tester.createGesture(kind: PointerDeviceKind.mouse);
      await mouse.addPointer(location: Offset.zero);

      await mouse.moveTo(tester.getCenter(find.text('Pixel 8')));
      await tester.pumpAndSettle();

      expect(lookOf(tester, row), looksLike(disabled));
    });

    testWidgets('shows keyboard focus without moving', (tester) async {
      await pumpRow(tester);
      final normal = lookOf(tester, row);
      final size = tester.getSize(row);

      await tester.sendKeyEvent(LogicalKeyboardKey.tab);
      await tester.pumpAndSettle();
      expect(lookOf(tester, row), differsFrom(normal));
      expect(tester.getSize(row), size);

      FocusManager.instance.primaryFocus!.unfocus();
      await tester.pumpAndSettle();
      expect(lookOf(tester, row), looksLike(normal));
    });

    testWidgets('drops its focus outline when its button gets focus', (
      tester,
    ) async {
      // The row's own boxes, without those of the button in it.
      Set<Decoration> rowBoxes() => tester
          .widgetList<DecoratedBox>(
            find.descendant(of: row, matching: find.byType(DecoratedBox)),
          )
          .where(
            (box) => find
                .descendant(
                  of: find.byType(AppButton),
                  matching: find.byWidget(box),
                )
                .evaluate()
                .isEmpty,
          )
          .map((box) => box.decoration)
          .toSet();
      await pumpRow(tester);
      final normal = rowBoxes();

      await tester.sendKeyEvent(LogicalKeyboardKey.tab);
      await tester.pumpAndSettle();
      expect(rowBoxes(), isNot(equals(normal)));

      await tester.sendKeyEvent(LogicalKeyboardKey.tab);
      await tester.pumpAndSettle();
      final focused = FocusManager.instance.primaryFocus!.context!;
      expect(
        find.ancestor(
          of: find.byWidget(focused.widget),
          matching: find.byType(AppButton),
        ),
        findsOneWidget,
        reason: 'The button in the row keeps the focus',
      );
      expect(rowBoxes(), equals(normal));
    });
  });
}
