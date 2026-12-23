import 'package:descpy_app/core/ui/tokens.dart';
import 'package:descpy_app/features/devices/presentation/devices_section.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

import '../../support/fake_sidecar_api.dart';
import '../../support/pump_app.dart';

const lightIssue = Color(0xFFB45309);
const darkIssue = Color(0xFFF5B544);

void main() {
  for (final (brightness, issue) in [
    (Brightness.light, lightIssue),
    (Brightness.dark, darkIssue),
  ]) {
    testWidgets('provides the ${brightness.name} token values', (tester) async {
      useSystemBrightness(tester, brightness);
      await pumpApp(tester, FakeSidecarApi());

      final context = tester.element(find.byType(DevicesSection));
      final theme = Theme.of(context);
      expect(theme.brightness, brightness);
      expect($accent.resolve(context), theme.colorScheme.primary);
      expect($text.resolve(context), theme.colorScheme.onSurface);
      expect($bodyText.resolve(context), theme.textTheme.bodyMedium);
      expect($issue.resolve(context), issue);
    });
  }

  testWidgets('follows the system mode while the app is open', (tester) async {
    useSystemBrightness(tester, Brightness.light);
    await pumpApp(tester, FakeSidecarApi());
    final context = tester.element(find.byType(DevicesSection));
    final lightAccent = $accent.resolve(context);

    useSystemBrightness(tester, Brightness.dark);
    await tester.pumpAndSettle();

    expect($issue.resolve(context), darkIssue);
    expect($accent.resolve(context), isNot(lightAccent));
    expect($accent.resolve(context), Theme.of(context).colorScheme.primary);
  });

  testWidgets('provides tokens to dialogs', (tester) async {
    await pumpApp(tester, FakeSidecarApi());

    late Color issue;
    final dialog = showDialog<void>(
      context: tester.element(find.byType(DevicesSection)),
      builder: (context) {
        issue = $issue.resolve(context);
        return const SizedBox();
      },
    );
    await tester.pumpAndSettle();

    expect(issue, lightIssue);
    Navigator.of(tester.element(find.byType(DevicesSection))).pop();
    await dialog;
  });
}
