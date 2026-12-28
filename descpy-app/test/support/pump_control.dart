import 'package:descpy_app/core/ui/app_theme.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

/// Shows [control] alone on a page, in the colors of the app.
Future<void> pumpControl(WidgetTester tester, Widget control) async {
  await tester.pumpWidget(
    MaterialApp(
      theme: AppTheme.materialTheme(Brightness.light),
      darkTheme: AppTheme.materialTheme(Brightness.dark),
      builder: (context, navigator) => AppTheme(child: navigator!),
      home: Scaffold(body: Center(child: control)),
    ),
  );
  await tester.pumpAndSettle();
}

/// The color behind a control on a page.
Color surfaceOf(Brightness brightness) =>
    AppTheme.materialTheme(brightness).colorScheme.surface;

/// The color in which [text] is drawn.
Color textColorOf(WidgetTester tester, String text) => tester
    .widget<RichText>(
      find.descendant(of: find.text(text), matching: find.byType(RichText)),
    )
    .text
    .style!
    .color!;
