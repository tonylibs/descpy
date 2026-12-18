import 'dart:async';
import 'dart:ui';

import 'package:descpy_app/core/api/health_report.dart';
import 'package:descpy_app/core/api/sidecar_exception.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../support/fake_sidecar_api.dart';
import '../../support/pump_app.dart';

const missing = Unhealthy(
  reason: 'A required component is missing or damaged.',
  hint: 'Reinstall descpy, then try again.',
);
const bannerTitle = "Can't mirror devices";
const serviceDown = "descpy service isn't running";

void main() {
  testWidgets('shows Checking until the first check has finished', (
    tester,
  ) async {
    final api = FakeSidecarApi()..healthGate = Completer();
    await pumpApp(tester, api);

    expect(find.text('Checking…'), findsOneWidget);
    expect(find.text(bannerTitle), findsNothing);
    expect(isButtonEnabled(tester, 'Open mirror'), isFalse);

    api.healthGate!.complete();
    await tester.pumpAndSettle();

    expect(find.text('Ready'), findsOneWidget);
    expect(find.text('Checking…'), findsNothing);
  });

  testWidgets('shows Ready and no banner when healthy', (tester) async {
    await pumpApp(tester, FakeSidecarApi());

    expect(find.text('Ready'), findsOneWidget);
    expect(find.text(bannerTitle), findsNothing);
    expect(find.text('Retry'), findsNothing);
    expect(isButtonEnabled(tester, 'Open mirror'), isTrue);
  });

  testWidgets('explains a problem and keeps the page visible', (tester) async {
    await pumpApp(tester, FakeSidecarApi(health: missing));

    expect(find.text('Issue'), findsOneWidget);
    expect(find.text(bannerTitle), findsOneWidget);
    expect(find.text(missing.reason), findsOneWidget);
    expect(find.text(missing.hint), findsOneWidget);
    expect(isButtonEnabled(tester, 'Retry'), isTrue);
    expect(isButtonEnabled(tester, 'Open mirror'), isFalse);
  });

  testWidgets('announces the banner to screen readers', (tester) async {
    await pumpApp(tester, FakeSidecarApi(health: missing));

    expect(
      tester.getSemantics(find.text(bannerTitle)),
      isSemantics(
        isLiveRegion: true,
        label: '$bannerTitle\n${missing.reason}\n${missing.hint}',
      ),
    );
  });

  testWidgets('hides the raw error of an unusable answer', (tester) async {
    await pumpApp(
      tester,
      FakeSidecarApi(
        healthError: const SidecarResponseException(
          'sidecar returned HTTP 500',
        ),
      ),
    );

    expect(find.text('Issue'), findsOneWidget);
    expect(find.text("descpy couldn't check its setup."), findsOneWidget);
    expect(
      find.text("Try again. If that doesn't help, restart descpy."),
      findsOneWidget,
    );
    expect(find.textContaining('500'), findsNothing);
    expect(isButtonEnabled(tester, 'Open mirror'), isFalse);
  });

  testWidgets('shows a problem when the API client cannot be created', (
    tester,
  ) async {
    await pumpAppWith(tester, () => throw const FormatException('bad URL'));

    expect(find.text("descpy couldn't check its setup."), findsOneWidget);
    expect(find.textContaining('bad URL'), findsNothing);
  });

  testWidgets('replaces the page when the service is down', (tester) async {
    await pumpApp(
      tester,
      FakeSidecarApi(healthError: const SidecarUnreachableException()),
    );

    expect(find.text(serviceDown), findsOneWidget);
    expect(isButtonEnabled(tester, 'Retry'), isTrue);
    expect(find.text('descpy'), findsOneWidget);
    for (final text in ['Ready', 'Issue', bannerTitle, 'Open mirror']) {
      expect(find.text(text), findsNothing, reason: text);
    }
  });

  testWidgets('becomes Ready when Retry finds the problem fixed', (
    tester,
  ) async {
    final api = FakeSidecarApi(health: missing);
    await pumpApp(tester, api);

    api
      ..health = const Healthy()
      ..healthGate = Completer();
    await tester.tap(find.text('Retry'));
    await tester.pumpAndSettle();

    // The banner stays until the new result arrives.
    expect(find.text(bannerTitle), findsOneWidget);
    expect(find.text('Issue'), findsOneWidget);
    expect(isButtonEnabled(tester, 'Retry'), isFalse);

    api.healthGate!.complete();
    await tester.pumpAndSettle();

    expect(find.text('Ready'), findsOneWidget);
    expect(find.text(bannerTitle), findsNothing);
    expect(isButtonEnabled(tester, 'Open mirror'), isTrue);
  });

  testWidgets('keeps the service-down view until Retry succeeds', (
    tester,
  ) async {
    final api = FakeSidecarApi(
      healthError: const SidecarUnreachableException(),
    );
    await pumpApp(tester, api);

    api.healthGate = Completer();
    await tester.tap(find.text('Retry'));
    await tester.pumpAndSettle();
    expect(find.text(serviceDown), findsOneWidget);
    expect(isButtonEnabled(tester, 'Retry'), isFalse);

    api.healthGate!.complete();
    await tester.pumpAndSettle();
    expect(find.text(serviceDown), findsOneWidget);
    expect(isButtonEnabled(tester, 'Retry'), isTrue);

    api.healthError = null;
    await tester.tap(find.text('Retry'));
    await tester.pumpAndSettle();
    expect(find.text('Ready'), findsOneWidget);
    expect(api.healthCalls, 3);
  });

  for (final brightness in Brightness.values) {
    for (final (name, api) in [
      ('healthy page', FakeSidecarApi()),
      ('banner', FakeSidecarApi(health: missing)),
      (
        'service-down view',
        FakeSidecarApi(healthError: const SidecarUnreachableException()),
      ),
    ]) {
      testWidgets('keeps the $name readable in ${brightness.name} mode', (
        tester,
      ) async {
        useSystemBrightness(tester, brightness);
        await pumpApp(tester, api);

        await expectLater(tester, meetsGuideline(textContrastGuideline));
      });
    }
  }

  for (final (name, api) in [
    ('banner', FakeSidecarApi(health: missing)),
    (
      'service-down view',
      FakeSidecarApi(healthError: const SidecarUnreachableException()),
    ),
  ]) {
    testWidgets('keeps the $name usable in a narrow window', (tester) async {
      useNarrowWindowWithLargeText(tester);
      await pumpApp(tester, api);

      // An overflow would already have failed the test.
      await tester.ensureVisible(find.text('Retry'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Retry'));
      await tester.pumpAndSettle();

      expect(api.healthCalls, 2);
    });
  }
}
