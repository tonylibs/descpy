import 'package:descpy_app/core/ui/app_theme.dart';
import 'package:descpy_app/core/ui/choice_tiles.dart';
import 'package:flutter/gestures.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:naked_ui/naked_ui.dart';

import '../../support/contrast.dart';
import '../../support/look.dart';
import '../../support/pump_app.dart';
import '../../support/pump_control.dart';

void main() {
  late List<int> changes;

  Future<void> pumpTiles(
    WidgetTester tester, {
    bool isEnabled = true,
    int initial = 1,
  }) async {
    changes = [];
    var value = initial;
    await pumpControl(
      tester,
      StatefulBuilder(
        key: UniqueKey(),
        builder: (context, setState) => ChoiceTiles<int>(
          label: 'Starting size',
          choices: const {
            1: (icon: Icons.smartphone, text: 'Phone'),
            2: (icon: Icons.tablet, text: 'Tablet'),
            3: (icon: Icons.monitor, text: '1080p'),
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

  Finder tile(String text) => find.ancestor(
    of: find.text(text),
    matching: find.byType(NakedRadio<int>),
  );

  for (final duration in [
    const Duration(milliseconds: 50),
    kLongPressTimeout,
    const Duration(seconds: 2),
  ]) {
    testWidgets('chooses with a click of $duration on the picture', (
      tester,
    ) async {
      await pumpTiles(tester);
      final pointer = await tester.startGesture(
        tester.getCenter(find.byIcon(Icons.tablet)),
        kind: PointerDeviceKind.mouse,
      );
      await tester.pump();
      await tester.pump(duration);
      expect(changes, isEmpty);
      await pointer.up();
      await tester.pumpAndSettle();
      expect(changes, [2]);
    });
  }

  testWidgets('chooses with Tab and the arrow keys', (tester) async {
    await pumpTiles(tester);
    for (final key in [
      LogicalKeyboardKey.tab,
      LogicalKeyboardKey.arrowRight,
      LogicalKeyboardKey.arrowRight,
      LogicalKeyboardKey.arrowLeft,
    ]) {
      await tester.sendKeyEvent(key);
      await tester.pumpAndSettle();
    }
    expect(changes, [2, 3, 2]);
  });

  testWidgets('tells screen readers the name, the choices and the state', (
    tester,
  ) async {
    await pumpTiles(tester);
    Matcher isRadio({required bool checked, bool enabled = true}) =>
        isSemantics(
          isChecked: checked,
          hasCheckedState: true,
          isInMutuallyExclusiveGroup: true,
          hasEnabledState: true,
          isEnabled: enabled,
          hasTapAction: enabled,
        );
    expect(find.bySemanticsLabel('Starting size'), findsOneWidget);
    expect(find.bySemanticsLabel('Phone'), findsOneWidget);
    expect(tester.getSemantics(tile('Phone')), isRadio(checked: true));
    expect(tester.getSemantics(tile('Tablet')), isRadio(checked: false));

    await pumpTiles(tester, isEnabled: false);
    expect(
      tester.getSemantics(tile('Phone')),
      isRadio(checked: true, enabled: false),
    );
    await tester.tap(find.text('Tablet'), warnIfMissed: false);
    expect(changes, isEmpty);
  });

  for (final text in ['Phone', 'Tablet']) {
    testWidgets(
      'the look of $text differs in each state',
      // On Android, the default in tests, Flutter's radio button shows no hover.
      variant: TargetPlatformVariant.only(TargetPlatform.windows),
      (tester) async {
        await pumpTiles(tester);
        final looks = [lookOf(tester, tile(text))];
        final size = tester.getSize(tile(text));

        final mouse = await tester.createGesture(kind: PointerDeviceKind.mouse);
        addTearDown(mouse.removePointer);
        await mouse.addPointer(location: Offset.zero);
        await mouse.moveTo(tester.getCenter(find.text(text)));
        await tester.pumpAndSettle();
        looks.add(lookOf(tester, tile(text)));

        await mouse.down(tester.getCenter(find.text(text)));
        await tester.pumpAndSettle();
        looks.add(lookOf(tester, tile(text)));
        await mouse.moveTo(Offset.zero);
        await mouse.up();
        await tester.pumpAndSettle();

        await pumpTiles(tester, isEnabled: false);
        looks.add(lookOf(tester, tile(text)));

        for (final (index, look) in looks.indexed) {
          for (final other in looks.skip(index + 1)) {
            expect(look, differsFrom(other));
          }
        }

        await pumpTiles(tester, initial: text == 'Phone' ? 1 : 2);
        final unfocused = lookOf(tester, tile(text));
        await tester.sendKeyEvent(LogicalKeyboardKey.tab);
        await tester.pumpAndSettle();
        expect(lookOf(tester, tile(text)), differsFrom(unfocused));
        expect(tester.getSize(tile(text)), size);
      },
    );
  }

  for (final brightness in Brightness.values) {
    testWidgets('is readable in ${brightness.name} mode', (tester) async {
      useSystemBrightness(tester, brightness);
      await pumpTiles(tester);
      final colors = AppTheme.materialTheme(brightness).colorScheme;
      for (final (text, background) in [
        ('Phone', colors.secondaryContainer),
        ('Tablet', colors.surface),
      ]) {
        expect(
          contrastRatio(textColorOf(tester, text), background),
          greaterThanOrEqualTo(4.5),
        );
        final icon = tester.widget<Icon>(
          find.descendant(of: tile(text), matching: find.byType(Icon)),
        );
        expect(contrastRatio(icon.color!, background), greaterThanOrEqualTo(3));
      }
    });
  }

  testWidgets('wraps in a narrow window with large text', (tester) async {
    useNarrowWindowWithLargeText(tester);
    await pumpTiles(tester);
    await tester.tap(find.text('1080p'));
    expect(changes, [3]);
  });
}
