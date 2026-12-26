import 'package:descpy_app/core/ui/app_theme.dart';
import 'package:descpy_app/core/ui/letter_tile.dart';
import 'package:descpy_app/core/ui/tokens.dart';
import 'package:flutter/gestures.dart';
import 'package:flutter/semantics.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:remix/remix.dart' show RemixSpinner;

import '../../support/contrast.dart';
import '../../support/look.dart';
import '../../support/pump_app.dart';

void main() {
  late int presses;
  late List<Offset> menus;
  final tile = find.byType(LetterTile);

  Future<void> pumpTile(
    WidgetTester tester, {
    String name = 'Chrome',
    bool isEnabled = true,
    bool isBusy = false,
    bool isAsleep = false,
    double width = 112,
  }) async {
    presses = 0;
    menus = [];
    await tester.pumpWidget(
      MaterialApp(
        builder: (context, navigator) => AppTheme(child: navigator!),
        home: Center(
          child: Builder(
            builder: (context) => SizedBox(
              width: width,
              height: LetterTile.heightOf(context),
              child: LetterTile(
                name: name,
                colorKey: 'com.android.chrome',
                isBusy: isBusy,
                isAsleep: isAsleep,
                onPressed: isEnabled ? () => presses++ : null,
                onMenu: menus.add,
              ),
            ),
          ),
        ),
      ),
    );
    // Not settling: the spinner of a busy tile never ends.
    await tester.pump(const Duration(milliseconds: 100));
  }

  Future<void> hold(WidgetTester tester, Duration duration) async {
    final pointer = await tester.startGesture(
      tester.getCenter(tile),
      kind: PointerDeviceKind.mouse,
    );
    // The frame that the app draws after each pointer down.
    await tester.pump();
    await tester.pump(duration);
    expect(presses, 0);
    await pointer.up();
    await tester.pump(const Duration(milliseconds: 100));
  }

  SemanticsData semanticsOf(WidgetTester tester, [String name = 'Chrome']) =>
      tester.getSemantics(find.text(name)).getSemanticsData();

  for (final duration in [
    const Duration(milliseconds: 50),
    kLongPressTimeout,
    const Duration(seconds: 2),
  ]) {
    testWidgets('presses once when released after $duration', (tester) async {
      await pumpTile(tester);
      await hold(tester, duration);
      expect(presses, 1);
    });

    testWidgets('ignores a click of $duration while busy or disabled', (
      tester,
    ) async {
      await pumpTile(tester, isBusy: true);
      await hold(tester, duration);
      expect(presses, 0);

      await pumpTile(tester, isEnabled: false);
      await hold(tester, duration);
      expect(presses, 0);
    });
  }

  for (final key in [LogicalKeyboardKey.enter, LogicalKeyboardKey.space]) {
    testWidgets('presses with Tab and ${key.keyLabel}, unless busy', (
      tester,
    ) async {
      await pumpTile(tester);
      await tester.sendKeyEvent(LogicalKeyboardKey.tab);
      await tester.sendKeyEvent(key);
      await tester.pump();
      expect(presses, 1);

      // The same tile becomes busy, and keeps the focus.
      await pumpTile(tester, isBusy: true);
      await tester.sendKeyEvent(key);
      await tester.pump();
      expect(presses, 0);
      expect(
        semanticsOf(tester).flagsCollection.isFocused.toBoolOrNull(),
        true,
      );
    });
  }

  group('the menu', () {
    Future<void> rightClick(WidgetTester tester) async {
      await tester.tapAt(
        tester.getTopLeft(tile) + const Offset(20, 30),
        buttons: kSecondaryButton,
        kind: PointerDeviceKind.mouse,
      );
      await tester.pump();
    }

    Future<void> pressMenuKeys(WidgetTester tester) async {
      await tester.sendKeyEvent(LogicalKeyboardKey.contextMenu);
      await tester.sendKeyDownEvent(LogicalKeyboardKey.shiftLeft);
      await tester.sendKeyEvent(LogicalKeyboardKey.f10);
      await tester.sendKeyUpEvent(LogicalKeyboardKey.shiftLeft);
      await tester.pump();
    }

    testWidgets('is asked for with a right-click, at the pointer', (
      tester,
    ) async {
      await pumpTile(tester);
      await rightClick(tester);
      expect(menus, [const Offset(20, 30)]);
      expect(presses, 0);
    });

    testWidgets('is asked for with the keys, only with the focus', (
      tester,
    ) async {
      await pumpTile(tester);
      await pressMenuKeys(tester);
      expect(menus, isEmpty);

      await tester.sendKeyEvent(LogicalKeyboardKey.tab);
      // Without Shift, F10 isn't a key for the menu.
      await tester.sendKeyEvent(LogicalKeyboardKey.f10);
      expect(menus, isEmpty);

      await pressMenuKeys(tester);
      final center = tester.getSize(tile).center(Offset.zero);
      expect(menus, [center, center]);
      expect(presses, 0);
    });

    testWidgets('is not available while busy or disabled', (tester) async {
      await pumpTile(tester);
      await tester.sendKeyEvent(LogicalKeyboardKey.tab);
      for (final isBusy in [true, false]) {
        await pumpTile(tester, isBusy: isBusy, isEnabled: isBusy);
        await rightClick(tester);
        await pressMenuKeys(tester);
        expect(menus, isEmpty);
      }
    });
  });

  testWidgets('is one button with its full name for screen readers', (
    tester,
  ) async {
    const name = 'An app with a name that is far too long for its tile';
    await pumpTile(tester, name: name);

    expect(
      tester.getSemantics(find.text(name)),
      isSemantics(
        label: name,
        isButton: true,
        isEnabled: true,
        hasEnabledState: true,
        hasTapAction: true,
        hasLongPressAction: false,
      ),
    );
    expect(tester.getSemantics(find.text(name)).childrenCount, 0);

    await pumpTile(tester, name: name, isBusy: true);
    expect(semanticsOf(tester, name).label, name);
    expect(semanticsOf(tester, name).hint, 'Opening');

    await pumpTile(tester, name: name, isEnabled: false);
    expect(
      semanticsOf(tester, name).flagsCollection.isEnabled.toBoolOrNull(),
      false,
    );
    expect(semanticsOf(tester, name).hasAction(SemanticsAction.tap), isFalse);
  });

  testWidgets('looks different in each state', (tester) async {
    await pumpTile(tester);
    final normal = lookOf(tester, tile);
    final looks = [normal];

    final pointer = await tester.createGesture(kind: PointerDeviceKind.mouse);
    addTearDown(pointer.removePointer);
    await pointer.addPointer(location: Offset.zero);
    await pointer.moveTo(tester.getCenter(tile));
    await tester.pumpAndSettle();
    looks.add(lookOf(tester, tile));

    await pointer.down(tester.getCenter(tile));
    await tester.pump(const Duration(milliseconds: 200));
    looks.add(lookOf(tester, tile));
    await pointer.up();
    await pointer.moveTo(Offset.zero);
    await tester.pumpAndSettle();
    expect(lookOf(tester, tile), looksLike(normal));

    await tester.sendKeyEvent(LogicalKeyboardKey.tab);
    await tester.pumpAndSettle();
    looks.add(lookOf(tester, tile));

    await pumpTile(tester, isEnabled: false);
    await tester.pumpAndSettle();
    looks.add(lookOf(tester, tile));

    for (final (index, look) in looks.indexed) {
      for (final other in looks.skip(index + 1)) {
        expect(look, differsFrom(other));
      }
    }
  });

  testWidgets('shows a spinner instead of the letter while busy', (
    tester,
  ) async {
    await pumpTile(tester);
    expect(find.text('C'), findsOneWidget);
    expect(find.byType(RemixSpinner), findsNothing);

    await pumpTile(tester, isBusy: true);
    expect(find.text('C'), findsNothing);
    expect(find.byType(RemixSpinner), findsOneWidget);
    expect(find.text('Chrome'), findsOneWidget);
  });

  testWidgets('shows a moon instead of the letter while asleep', (
    tester,
  ) async {
    await pumpTile(tester);
    expect(find.byIcon(Icons.bedtime), findsNothing);

    await pumpTile(tester, isAsleep: true);
    expect(find.byIcon(Icons.bedtime), findsOneWidget);
    expect(find.text('C'), findsNothing);
    expect(semanticsOf(tester, 'Chrome').label, 'Chrome, asleep');
    final awake = tester.widget<Icon>(find.byIcon(Icons.bedtime)).color;

    await pumpTile(tester, isAsleep: true, isEnabled: false);
    await tester.pumpAndSettle();
    final disabled = tester.widget<Icon>(find.byIcon(Icons.bedtime)).color;
    expect(disabled, isNot(awake));

    await pumpTile(tester, isAsleep: true, isBusy: true);
    expect(find.byIcon(Icons.bedtime), findsNothing);
    expect(find.byType(RemixSpinner), findsOneWidget);
  });

  for (final (name, first) in [
    ('chrome', 'C'),
    ('👨‍👩‍👧 Family', '👨‍👩‍👧'),
    ('điện thoại', 'Đ'),
    ('1Password', '1'),
  ]) {
    testWidgets('shows "$first" for "$name"', (tester) async {
      await pumpTile(tester, name: name);
      expect(find.text(first), findsOneWidget);
    });
  }

  testWidgets('shortens a long name at twice the text size', (tester) async {
    useNarrowWindowWithLargeText(tester);
    const name = 'An app with a name that is far too long for its tile';
    await pumpTile(tester, name: name, width: 100);

    expect(tester.takeException(), isNull);
    final paragraph = tester.renderObject<RenderBox>(find.text(name));
    expect(
      tester.getRect(tile).contains(paragraph.localToGlobal(Offset.zero)),
      isTrue,
    );
    // Both lines are completely visible.
    final text = tester.widget<Text>(find.text(name));
    expect(text.maxLines, 2);
    expect(paragraph.size.height, greaterThanOrEqualTo(2 * 2 * 12));
  });

  for (final brightness in Brightness.values) {
    testWidgets('has readable letters in ${brightness.name} mode', (
      tester,
    ) async {
      useSystemBrightness(tester, brightness);
      await tester.pumpWidget(
        MaterialApp(
          theme: AppTheme.materialTheme(Brightness.light),
          darkTheme: AppTheme.materialTheme(Brightness.dark),
          builder: (context, navigator) => AppTheme(child: navigator!),
          home: const SizedBox(),
        ),
      );
      final context = tester.element(find.byType(SizedBox).last);
      final tiles = <Color>{};
      for (final colors in $letterTileColors) {
        final background = colors.tile.resolve(context);
        tiles.add(background);
        expect(
          contrastRatio(background, colors.letter.resolve(context)),
          greaterThanOrEqualTo(4.5),
          reason: '$colors',
        );
      }
      expect(tiles, hasLength($letterTileColors.length));
    });
  }

  test('gives a package the same color on every run', () {
    // 1 + 2 + 3 letters "a" (97): written out, so that a hash can't pass.
    expect(LetterTile.colorIndexOf('a'), 97 % $letterTileColors.length);
    expect(LetterTile.colorIndexOf('aa'), 194 % $letterTileColors.length);
    expect({
      for (final package in ['com.a', 'com.b', 'com.c', 'com.d'])
        LetterTile.colorIndexOf(package),
    }, hasLength(4));
  });
}
