import 'package:descpy_app/core/ui/app_text_field.dart';
import 'package:descpy_app/core/ui/app_theme.dart';
import 'package:flutter/gestures.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../../support/look.dart';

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
