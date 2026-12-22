import 'package:descpy_app/core/ui/app_theme.dart';
import 'package:descpy_app/core/ui/choice_group.dart';
import 'package:flutter/gestures.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../../support/contrast.dart';
import '../../support/look.dart';
import '../../support/pump_app.dart';

void main() {
  late List<String> changes;

  Future<void> pumpGroup(
    WidgetTester tester, {
    bool isEnabled = true,
    String initial = 'best',
  }) async {
    changes = [];
    var value = initial;
    await tester.pumpWidget(
      MaterialApp(
        key: UniqueKey(),
        theme: AppTheme.materialTheme(Brightness.light),
        darkTheme: AppTheme.materialTheme(Brightness.dark),
        builder: (context, navigator) => AppTheme(child: navigator!),
        home: Center(
          child: StatefulBuilder(
            builder: (context, setState) => ChoiceGroup<String>(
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
        ),
      ),
    );
    await tester.pumpAndSettle();
  }

  Finder radio(String name) => find.ancestor(
    of: find.text(name),
    matching: find.byWidgetPredicate(
      (widget) => widget.runtimeType.toString().startsWith('RemixRadio<'),
    ),
  );

  Matcher isRadio({required bool checked, bool enabled = true}) => isSemantics(
    isChecked: checked,
    hasCheckedState: true,
    isInMutuallyExclusiveGroup: true,
    hasEnabledState: true,
    isEnabled: enabled,
    hasTapAction: enabled,
  );

  group('choosing', () {
    for (final duration in [
      const Duration(milliseconds: 50),
      kLongPressTimeout,
      const Duration(seconds: 2),
    ]) {
      testWidgets('works with a click of $duration on the text', (
        tester,
      ) async {
        await pumpGroup(tester);
        final pointer = await tester.startGesture(
          tester.getCenter(find.text('Balanced')),
          kind: PointerDeviceKind.mouse,
        );
        // The frame that the app draws after each pointer down.
        await tester.pump();
        await tester.pump(duration);
        expect(changes, isEmpty);

        await pointer.up();
        await tester.pumpAndSettle();

        expect(changes, ['balanced']);
      });
    }

    testWidgets('works with Tab and the arrow keys', (tester) async {
      await pumpGroup(tester);

      await tester.sendKeyEvent(LogicalKeyboardKey.tab);
      await tester.sendKeyEvent(LogicalKeyboardKey.arrowRight);
      await tester.pumpAndSettle();
      await tester.sendKeyEvent(LogicalKeyboardKey.arrowDown);
      await tester.pumpAndSettle();
      await tester.sendKeyEvent(LogicalKeyboardKey.arrowLeft);
      await tester.pumpAndSettle();

      expect(changes, ['balanced', 'low', 'balanced']);
    });

    testWidgets('does nothing while disabled', (tester) async {
      await pumpGroup(tester, isEnabled: false);

      await tester.tap(find.text('Balanced'));
      await tester.sendKeyEvent(LogicalKeyboardKey.tab);
      await tester.sendKeyEvent(LogicalKeyboardKey.arrowRight);
      await tester.pumpAndSettle();

      expect(changes, isEmpty);
    });
  });

  testWidgets('tells screen readers the name, the choices and the state', (
    tester,
  ) async {
    await pumpGroup(tester);
    expect(find.bySemanticsLabel('Quality'), findsOneWidget);
    expect(find.bySemanticsLabel('Best'), findsOneWidget);
    expect(tester.getSemantics(radio('Best')), isRadio(checked: true));
    expect(tester.getSemantics(radio('Balanced')), isRadio(checked: false));

    await pumpGroup(tester, isEnabled: false);
    expect(
      tester.getSemantics(radio('Best')),
      isRadio(checked: true, enabled: false),
    );
  });

  group('look', () {
    for (final name in ['Best', 'Balanced']) {
      // On Android, the default in tests, Flutter's radio button shows no hover.
      testWidgets(
        'of $name reacts to pointer and focus without moving',
        variant: TargetPlatformVariant.only(TargetPlatform.windows),
        (tester) async {
          await pumpGroup(tester, initial: 'best');
          final normal = lookOf(tester, radio(name));
          final size = tester.getSize(radio(name));
          final mouse = await tester.createGesture(
            kind: PointerDeviceKind.mouse,
          );
          await mouse.addPointer(location: Offset.zero);

          await mouse.moveTo(tester.getCenter(find.text(name)));
          await tester.pumpAndSettle();
          final hovered = lookOf(tester, radio(name));
          expect(hovered, differsFrom(normal));

          await mouse.down(tester.getCenter(find.text(name)));
          await tester.pumpAndSettle();
          expect(lookOf(tester, radio(name)), differsFrom(hovered));
          expect(lookOf(tester, radio(name)), differsFrom(normal));
          expect(tester.getSize(radio(name)), size);
          await mouse.moveTo(Offset.zero);
          await mouse.up();
          await tester.pumpAndSettle();

          await pumpGroup(
            tester,
            initial: name == 'Best' ? 'best' : 'balanced',
          );
          final unfocused = lookOf(tester, radio(name));
          await tester.sendKeyEvent(LogicalKeyboardKey.tab);
          await tester.pumpAndSettle();
          expect(lookOf(tester, radio(name)), differsFrom(unfocused));
          expect(tester.getSize(radio(name)), size);
        },
      );
    }

    testWidgets('differs when chosen or disabled', (tester) async {
      await pumpGroup(tester);
      final chosen = lookOf(tester, radio('Best'));
      final other = lookOf(tester, radio('Balanced'));
      expect(chosen, differsFrom(other));

      await pumpGroup(tester, isEnabled: false);
      expect(lookOf(tester, radio('Best')), differsFrom(chosen));
      expect(lookOf(tester, radio('Balanced')), differsFrom(other));
      expect(
        lookOf(tester, radio('Best')),
        differsFrom(lookOf(tester, radio('Balanced'))),
      );
    });

    for (final brightness in Brightness.values) {
      testWidgets('is readable in ${brightness.name} mode', (tester) async {
        useSystemBrightness(tester, brightness);
        await pumpGroup(tester);
        final page = AppTheme.materialTheme(brightness).colorScheme.surface;

        final text = tester.widget<RichText>(
          find.descendant(
            of: find.text('Balanced'),
            matching: find.byType(RichText),
          ),
        );
        expect(
          contrastRatio(text.text.style!.color!, page),
          greaterThanOrEqualTo(4.5),
        );
        for (final name in ['Best', 'Balanced']) {
          final ring = tester
              .widgetList<DecoratedBox>(
                find.descendant(
                  of: radio(name),
                  matching: find.byType(DecoratedBox),
                ),
              )
              .map((box) => box.decoration)
              .whereType<BoxDecoration>()
              .map((decoration) => decoration.border)
              .whereType<Border>()
              .first;
          expect(
            contrastRatio(ring.top.color, page),
            greaterThanOrEqualTo(3),
            reason: 'the ring of $name',
          );
        }
      });
    }
  });

  testWidgets('wraps in a narrow window with large text', (tester) async {
    useNarrowWindowWithLargeText(tester);
    await pumpGroup(tester);

    // An overflow would already have failed the test.
    expect(
      tester.getTopLeft(find.text('Low bandwidth')).dy,
      greaterThan(tester.getBottomLeft(find.text('Best')).dy),
    );
    await tester.tap(find.text('Low bandwidth'));
    expect(changes, ['low']);
  });
}
