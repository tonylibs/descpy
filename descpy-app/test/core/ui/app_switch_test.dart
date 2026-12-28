import 'package:descpy_app/core/ui/app_switch.dart';
import 'package:flutter/gestures.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart' hide Switch;

import '../../support/contrast.dart';
import '../../support/look.dart';
import '../../support/pump_app.dart';
import '../../support/pump_control.dart';

void main() {
  late List<bool> changes;
  final control = find.byType(AppSwitch);

  Future<void> pumpSwitch(
    WidgetTester tester, {
    bool isOn = false,
    bool isEnabled = true,
  }) async {
    changes = [];
    await pumpControl(
      tester,
      AppSwitch(
        key: UniqueKey(),
        label: 'Audio',
        isOn: isOn,
        onChanged: isEnabled ? changes.add : null,
      ),
    );
  }

  for (final duration in [
    const Duration(milliseconds: 50),
    kLongPressTimeout,
    const Duration(seconds: 2),
  ]) {
    testWidgets('switches with a click of $duration', (tester) async {
      await pumpSwitch(tester);
      final pointer = await tester.startGesture(
        tester.getCenter(control),
        kind: PointerDeviceKind.mouse,
      );
      await tester.pump();
      await tester.pump(duration);
      expect(changes, isEmpty);
      await pointer.up();
      await tester.pumpAndSettle();
      expect(changes, [true]);
    });
  }

  for (final key in [LogicalKeyboardKey.enter, LogicalKeyboardKey.space]) {
    testWidgets('switches with Tab and ${key.keyLabel}', (tester) async {
      await pumpSwitch(tester, isOn: true);
      await tester.sendKeyEvent(LogicalKeyboardKey.tab);
      await tester.sendKeyEvent(key);
      await tester.pumpAndSettle();
      expect(changes, [false]);
    });
  }

  testWidgets('is one switch with its state for screen readers', (
    tester,
  ) async {
    for (final isOn in [true, false]) {
      await pumpSwitch(tester, isOn: isOn);
      expect(
        tester.getSemantics(find.bySemanticsLabel('Audio')),
        isSemantics(
          label: 'Audio',
          hasToggledState: true,
          isToggled: isOn,
          hasEnabledState: true,
          isEnabled: true,
          hasTapAction: true,
        ),
      );
    }
    await pumpSwitch(tester, isEnabled: false);
    expect(
      tester.getSemantics(find.bySemanticsLabel('Audio')),
      isSemantics(hasEnabledState: true, isEnabled: false, hasTapAction: false),
    );
    await tester.tap(control, warnIfMissed: false);
    expect(changes, isEmpty);
  });

  for (final isOn in [true, false]) {
    testWidgets('looks different in each state while ${isOn ? 'on' : 'off'}', (
      tester,
    ) async {
      await pumpSwitch(tester, isOn: isOn);
      final looks = [lookOf(tester, control)];

      final pointer = await tester.createGesture(kind: PointerDeviceKind.mouse);
      addTearDown(pointer.removePointer);
      await pointer.addPointer(location: Offset.zero);
      await pointer.moveTo(tester.getCenter(control));
      await tester.pumpAndSettle();
      looks.add(lookOf(tester, control));

      await pointer.down(tester.getCenter(control));
      await tester.pump(const Duration(milliseconds: 200));
      looks.add(lookOf(tester, control));
      await pointer.moveTo(Offset.zero);
      await pointer.up();
      await tester.pumpAndSettle();

      await tester.sendKeyEvent(LogicalKeyboardKey.tab);
      await tester.pumpAndSettle();
      looks.add(lookOf(tester, control));

      await pumpSwitch(tester, isOn: isOn, isEnabled: false);
      looks.add(lookOf(tester, control));

      for (final (index, look) in looks.indexed) {
        for (final other in looks.skip(index + 1)) {
          expect(look, differsFrom(other));
        }
      }
    });
  }

  for (final brightness in Brightness.values) {
    testWidgets('stands out in ${brightness.name} mode', (tester) async {
      useSystemBrightness(tester, brightness);
      for (final isOn in [true, false]) {
        await pumpSwitch(tester, isOn: isOn);
        final ring = lookOf(tester, control).$1
            .whereType<BoxDecoration>()
            .map((decoration) => decoration.border)
            .whereType<Border>()
            .first;
        expect(
          contrastRatio(ring.top.color, surfaceOf(brightness)),
          greaterThanOrEqualTo(3),
        );
      }
    });
  }
}
