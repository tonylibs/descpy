import 'package:descpy_app/core/ui/app_text_field.dart';
import 'package:descpy_app/core/ui/app_theme.dart';
import 'package:flutter/gestures.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../../support/contrast.dart';
import '../../support/look.dart';
import '../../support/pump_app.dart';
import '../../support/pump_control.dart';

void main() {
  late List<String> changes;
  final field = find.byType(AppTextField);

  Future<void> pumpField(WidgetTester tester, {bool isEnabled = true}) async {
    changes = [];
    await tester.pumpWidget(
      MaterialApp(
        builder: (context, navigator) => AppTheme(child: navigator!),
        home: Scaffold(
          body: Center(
            child: SizedBox(
              width: 300,
              child: AppTextField(
                label: 'Search apps',
                icon: Icons.search,
                onChanged: isEnabled ? changes.add : null,
              ),
            ),
          ),
        ),
      ),
    );
    await tester.pumpAndSettle();
  }

  testWidgets('reports typing and clearing', (tester) async {
    await pumpField(tester);
    expect(find.text('Search apps'), findsOneWidget);

    await tester.enterText(find.byType(EditableText), 'chr');
    await tester.pumpAndSettle();
    expect(find.text('Search apps'), findsNothing);

    await tester.enterText(find.byType(EditableText), '');
    await tester.pumpAndSettle();

    expect(changes, ['chr', '']);
    expect(find.text('Search apps'), findsOneWidget);
  });

  testWidgets('shows hover and focus, also after a click', (tester) async {
    await pumpField(tester);
    final normal = lookOf(tester, field);

    final pointer = await tester.createGesture(kind: PointerDeviceKind.mouse);
    addTearDown(pointer.removePointer);
    await pointer.addPointer(location: Offset.zero);
    await pointer.moveTo(tester.getCenter(field));
    await tester.pumpAndSettle();
    final hovered = lookOf(tester, field);
    expect(hovered, differsFrom(normal));

    await pointer.moveTo(Offset.zero);
    // The icon belongs to the field: a click on it focuses the field.
    await tester.tap(find.byIcon(Icons.search));
    await tester.pumpAndSettle();
    final focused = lookOf(tester, field);
    expect(focused, differsFrom(normal));
    expect(focused, differsFrom(hovered));
    expect(
      tester
          .state<EditableTextState>(find.byType(EditableText))
          .widget
          .focusNode
          .hasFocus,
      isTrue,
    );
  });

  testWidgets('has a name for screen readers', (tester) async {
    await pumpField(tester);
    final data = tester
        .getSemantics(find.byType(EditableText))
        .getSemanticsData();
    expect(data.label, 'Search apps');
    expect(data.hint, isEmpty);
    expect(data.flagsCollection.isTextField, isTrue);
    expect(data.flagsCollection.isEnabled.toBoolOrNull(), isTrue);
  });

  group('an error', () {
    Future<void> pumpError(WidgetTester tester, String? text) async {
      await pumpControl(
        tester,
        SizedBox(
          width: 220,
          child: AppTextField(
            label: 'Name',
            placeholder: '',
            errorText: text,
            onChanged: (_) {},
          ),
        ),
      );
    }

    testWidgets('is shown, and announced with the field', (tester) async {
      await pumpError(tester, null);
      final normal = lookOf(tester, field);

      await pumpError(tester, 'Enter a name.');
      expect(find.text('Enter a name.'), findsOneWidget);
      expect(find.text('Name'), findsNothing);
      expect(lookOf(tester, field), differsFrom(normal));
      final data = tester
          .getSemantics(find.byType(EditableText))
          .getSemanticsData();
      expect(data.label, 'Name');
      expect(data.hint, 'Enter a name.');
      expect(data.flagsCollection.isLiveRegion, isTrue);

      await pumpError(tester, null);
      expect(find.text('Enter a name.'), findsNothing);
      expect(lookOf(tester, field), looksLike(normal));
    });

    for (final brightness in Brightness.values) {
      testWidgets('is readable in ${brightness.name} mode with large text', (
        tester,
      ) async {
        useSystemBrightness(tester, brightness);
        useNarrowWindowWithLargeText(tester);
        const text = 'A template with this name exists.';
        await pumpError(tester, text);

        // An overflow would already have failed the test.
        expect(
          contrastRatio(textColorOf(tester, text), surfaceOf(brightness)),
          greaterThanOrEqualTo(4.5),
        );
      });
    }
  });

  testWidgets('reports Enter', (tester) async {
    var submits = 0;
    await pumpControl(
      tester,
      AppTextField(
        label: 'Name',
        onChanged: (_) {},
        onSubmitted: () => submits++,
      ),
    );
    await tester.enterText(find.byType(EditableText), 'Video');
    await tester.testTextInput.receiveAction(TextInputAction.done);
    expect(submits, 1);
  });

  testWidgets('cannot be used while disabled', (tester) async {
    await pumpField(tester);
    final normal = lookOf(tester, field);

    await pumpField(tester, isEnabled: false);
    await tester.tap(field, warnIfMissed: false);
    await tester.pumpAndSettle();

    expect(lookOf(tester, field), differsFrom(normal));
    expect(tester.testTextInput.hasAnyClients, isFalse);
    final data = tester
        .getSemantics(find.byType(EditableText))
        .getSemanticsData();
    expect(data.flagsCollection.isEnabled.toBoolOrNull(), isFalse);
  });
}
