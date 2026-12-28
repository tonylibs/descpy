import 'package:descpy_app/core/ui/app_dropdown.dart';
import 'package:descpy_app/core/ui/app_popup.dart';
import 'package:descpy_app/core/ui/app_theme.dart';
import 'package:flutter/gestures.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../../support/contrast.dart';
import '../../support/look.dart';
import '../../support/pump_app.dart';
import '../../support/pump_control.dart';

void main() {
  late List<String> changes;
  final select = find.byType(AppDropdown);

  Future<void> pumpSelect(WidgetTester tester, {bool isEnabled = true}) async {
    changes = [];
    var value = 'best';
    await pumpControl(
      tester,
      StatefulBuilder(
        builder: (context, setState) => AppSelect<String>(
          label: 'Quality',
          choices: const {
            'best': 'Best',
            'balanced': 'Balanced',
            'low': 'Low bandwidth',
          },
          value: value,
          onChanged: isEnabled
              ? (chosen) {
                  changes.add(chosen);
                  setState(() => value = chosen);
                }
              : null,
        ),
      ),
    );
  }

  Finder choice(String label) => find.widgetWithText(PopupChoice, label);

  Future<void> hold(
    WidgetTester tester,
    Finder control,
    Duration duration,
  ) async {
    final pointer = await tester.startGesture(
      tester.getCenter(control),
      kind: PointerDeviceKind.mouse,
    );
    // The frame that the app draws after each pointer down.
    await tester.pump();
    await tester.pump(duration);
    await pointer.up();
    await tester.pumpAndSettle();
  }

  Future<void> press(WidgetTester tester, LogicalKeyboardKey key) async {
    await tester.sendKeyEvent(key);
    await tester.pumpAndSettle();
  }

  bool hasFocus(WidgetTester tester) =>
      tester
          .getSemantics(find.bySemanticsLabel('Quality'))
          .getSemanticsData()
          .flagsCollection
          .isFocused
          .toBoolOrNull() ??
      false;

  for (final duration in [
    const Duration(milliseconds: 50),
    kLongPressTimeout,
    const Duration(seconds: 2),
  ]) {
    testWidgets('opens and chooses with clicks of $duration', (tester) async {
      await pumpSelect(tester);
      await hold(tester, select, duration);
      expect(choice('Balanced'), findsOneWidget);

      await hold(tester, choice('Balanced'), duration);
      expect(changes, ['balanced']);
      expect(find.byType(PopupChoice), findsNothing);
      expect(find.text('Balanced'), findsOneWidget);
    });
  }

  testWidgets('works with only the keyboard, and gets the focus back', (
    tester,
  ) async {
    await pumpSelect(tester);
    await press(tester, LogicalKeyboardKey.tab);
    await press(tester, LogicalKeyboardKey.enter);
    // Starts at the current choice.
    await press(tester, LogicalKeyboardKey.arrowDown);
    await press(tester, LogicalKeyboardKey.enter);
    expect(changes, ['balanced']);
    expect(find.byType(PopupChoice), findsNothing);
    expect(hasFocus(tester), isTrue);

    await press(tester, LogicalKeyboardKey.space);
    expect(find.byType(PopupChoice), findsNWidgets(3));
    await press(tester, LogicalKeyboardKey.escape);
    expect(find.byType(PopupChoice), findsNothing);
    expect(changes, ['balanced']);
    expect(hasFocus(tester), isTrue);
  });

  testWidgets('closes with a second click, and with one outside', (
    tester,
  ) async {
    await pumpSelect(tester);
    await tester.tap(select);
    await tester.pumpAndSettle();
    await tester.tap(select, warnIfMissed: false);
    await tester.pumpAndSettle();
    expect(find.byType(PopupChoice), findsNothing);

    await tester.tap(select);
    await tester.pumpAndSettle();
    await tester.tapAt(const Offset(5, 5));
    await tester.pumpAndSettle();
    expect(find.byType(PopupChoice), findsNothing);
    expect(changes, isEmpty);
  });

  testWidgets('choosing the current value changes nothing', (tester) async {
    await pumpSelect(tester);
    await tester.tap(select);
    await tester.pumpAndSettle();
    await tester.tap(choice('Best'));
    await tester.pumpAndSettle();
    expect(changes, isEmpty);
    expect(find.byType(PopupChoice), findsNothing);
  });

  testWidgets('is one button with name, value and state for screen readers', (
    tester,
  ) async {
    await pumpSelect(tester);
    Matcher isDropdown({required bool isOpen}) => isSemantics(
      label: 'Quality',
      value: 'Best',
      isButton: true,
      hasEnabledState: true,
      isEnabled: true,
      hasExpandedState: true,
      isExpanded: isOpen,
      hasTapAction: true,
      hasLongPressAction: false,
    );
    expect(
      tester.getSemantics(find.bySemanticsLabel('Quality')),
      isDropdown(isOpen: false),
    );
    expect(
      tester
          .getSemantics(find.bySemanticsLabel('Quality'))
          .mergeAllDescendantsIntoThisNode,
      isTrue,
    );

    await tester.tap(select);
    await tester.pumpAndSettle();
    expect(
      tester.getSemantics(find.bySemanticsLabel('Quality')),
      isDropdown(isOpen: true),
    );
    expect(
      tester.getSemantics(find.text('Best').last),
      isSemantics(label: 'Best', isButton: true, isSelected: true),
    );
    expect(
      tester.getSemantics(find.text('Balanced').last),
      isSemantics(label: 'Balanced', isButton: true, isSelected: false),
    );
  });

  testWidgets('does nothing while disabled', (tester) async {
    await pumpSelect(tester, isEnabled: false);
    await tester.tap(select, warnIfMissed: false);
    await press(tester, LogicalKeyboardKey.tab);
    await press(tester, LogicalKeyboardKey.enter);
    expect(find.byType(PopupChoice), findsNothing);
    expect(
      tester.getSemantics(find.bySemanticsLabel('Quality')),
      isSemantics(hasEnabledState: true, isEnabled: false, hasTapAction: false),
    );
  });

  testWidgets('looks different in each state', (tester) async {
    await pumpSelect(tester);
    final looks = [lookOf(tester, select)];
    final size = tester.getSize(select);

    final pointer = await tester.createGesture(kind: PointerDeviceKind.mouse);
    addTearDown(pointer.removePointer);
    await pointer.addPointer(location: Offset.zero);
    await pointer.moveTo(tester.getCenter(select));
    await tester.pumpAndSettle();
    looks.add(lookOf(tester, select));

    await pointer.down(tester.getCenter(select));
    await tester.pump(const Duration(milliseconds: 200));
    looks.add(lookOf(tester, select));
    await pointer.moveTo(Offset.zero);
    await pointer.up();
    await tester.pumpAndSettle();

    await press(tester, LogicalKeyboardKey.tab);
    looks.add(lookOf(tester, select));
    expect(tester.getSize(select), size);

    await pumpSelect(tester, isEnabled: false);
    looks.add(lookOf(tester, select));

    for (final (index, look) in looks.indexed) {
      for (final other in looks.skip(index + 1)) {
        expect(look, differsFrom(other));
      }
    }
  });

  for (final brightness in Brightness.values) {
    testWidgets('is readable in ${brightness.name} mode', (tester) async {
      useSystemBrightness(tester, brightness);
      await pumpSelect(tester);
      expect(
        contrastRatio(textColorOf(tester, 'Best'), surfaceOf(brightness)),
        greaterThanOrEqualTo(4.5),
      );
      await tester.tap(select);
      await tester.pumpAndSettle();
      expect(
        contrastRatio(
          textColorOf(tester, 'Balanced'),
          AppTheme.materialTheme(brightness).colorScheme.surfaceContainer,
        ),
        greaterThanOrEqualTo(4.5),
      );
    });
  }

  testWidgets('scrolls in a narrow window with large text', (tester) async {
    useNarrowWindowWithLargeText(tester);
    tester.view.physicalSize = const Size(240, 260);
    await pumpSelect(tester);
    await tester.tap(select);
    await tester.pumpAndSettle();

    await tester.ensureVisible(choice('Low bandwidth'));
    await tester.pumpAndSettle();
    final popup = tester.getRect(find.byType(SingleChildScrollView));
    expect(popup.left, greaterThanOrEqualTo(8));
    expect(popup.right, lessThanOrEqualTo(232));
    await tester.tap(choice('Low bandwidth'));
    await tester.pumpAndSettle();
    expect(changes, ['low']);
  });
}
