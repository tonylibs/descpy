import 'dart:async';

import 'package:descpy_app/core/api/feature.dart';
import 'package:descpy_app/core/api/health_report.dart';
import 'package:descpy_app/core/api/sidecar_exception.dart';
import 'package:descpy_app/core/health/health_providers.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../support/fake_sidecar_api.dart';
import '../../support/pump_app.dart';
import 'launcher_robot.dart';

void main() {
  testWidgets('shows Mirror first, with its options and values', (
    tester,
  ) async {
    await pumpApp(tester, FakeSidecarApi());

    expect(tester.getSemantics(find.text('Mirror')), isFeature(chosen: true));
    expect(tester.getSemantics(find.text('Dex')), isFeature(chosen: false));
    expect(find.text(mirror.description), findsOneWidget);
    expect(find.text('Quality'), findsOneWidget);
    expect(isChosen(tester, 'Balanced'), isTrue);
    expect(isChosen(tester, 'Best'), isFalse);
    expect(isChosen(tester, 'Main screen'), isTrue);
    expect(find.text('When the window closes'), findsNothing);
    expect(
      tester.getTopLeft(find.text('Dex')).dy,
      tester.getTopLeft(find.text('Mirror')).dy,
      reason: 'next to each other when there is room',
    );
  });

  testWidgets('shows the options of the chosen feature and keeps changes', (
    tester,
  ) async {
    await pumpApp(tester, FakeSidecarApi());
    await scrollAndTap(tester, find.text('Best'));

    await scrollAndTap(tester, find.text('Dex'));
    expect(tester.getSemantics(find.text('Dex')), isFeature(chosen: true));
    expect(find.text('Quality'), findsNothing);
    expect(isChosen(tester, 'Close apps'), isTrue);

    await scrollAndTap(tester, find.text('Mirror'));
    expect(isChosen(tester, 'Best'), isTrue);
  });

  testWidgets('can be used with the keyboard', (tester) async {
    final api = FakeSidecarApi();
    await pumpApp(tester, api);

    await tabTo(tester, 'Dex');
    await tester.sendKeyEvent(LogicalKeyboardKey.enter);
    await tester.pumpAndSettle();
    expect(tester.getSemantics(find.text('Dex')), isFeature(chosen: true));

    await tester.sendKeyEvent(LogicalKeyboardKey.tab);
    await tester.sendKeyEvent(LogicalKeyboardKey.arrowLeft);
    await tester.pumpAndSettle();
    expect(isChosen(tester, 'Move apps to the phone'), isTrue);

    await tabTo(tester, 'Run');
    await tester.sendKeyEvent(LogicalKeyboardKey.enter);
    await tester.pumpAndSettle();
    expect(api.runs.single.featureId, 'dex');
    expect(api.runs.single.options, {'on-close': 'move'});
  });

  testWidgets('needs no app change for a new feature', (tester) async {
    final api = FakeSidecarApi(
      features: const [
        Feature(
          id: 'recorder',
          name: 'Recorder',
          description: 'Made up for this test.',
          options: [
            FeatureOption(
              id: 'format',
              name: 'Format',
              choices: [
                Choice(value: 'mp4', name: 'MP4'),
                Choice(value: 'mkv', name: 'MKV'),
              ],
              value: 'mp4',
            ),
          ],
        ),
      ],
    );
    await pumpApp(tester, api);

    await scrollAndTap(tester, find.text('MKV'));
    await run(tester);

    expect(api.runs.single.featureId, 'recorder');
    expect(api.runs.single.options, {'format': 'mkv'});
    expect(find.text('Recorder was launched.'), findsOneWidget);
  });

  testWidgets('loads the features again after a failure', (tester) async {
    final api = FakeSidecarApi()
      ..featuresError = const SidecarResponseException('storage unavailable');
    await pumpApp(tester, api);

    expect(find.text(failedText), findsOneWidget);
    expect(find.textContaining('storage'), findsNothing);
    expect(api.healthCalls, 2);
    expect(isButtonEnabled(tester, 'Run'), isFalse);

    api.featuresError = null;
    await scrollAndTap(tester, find.text('Try again'));
    expect(find.text(failedText), findsNothing);
    expect(find.text('Mirror'), findsOneWidget);
    expect(isButtonEnabled(tester, 'Run'), isTrue);
  });

  testWidgets('loads the features once descpy is ready', (tester) async {
    final api = FakeSidecarApi()..healthGate = Completer();
    await pumpApp(tester, api);
    expect(api.featuresCalls, 0);
    expect(isButtonEnabled(tester, 'Run'), isFalse);

    api.healthGate!.complete();
    await tester.pumpAndSettle();
    expect(find.text('Mirror'), findsOneWidget);
  });

  testWidgets('keeps changes while descpy has a problem', (tester) async {
    final api = FakeSidecarApi();
    await pumpApp(tester, api);
    await scrollAndTap(tester, find.text('Dex'));
    await scrollAndTap(tester, find.text('Move apps to the phone'));

    api.health = unhealthy;
    container(tester).invalidate(healthProvider);
    await tester.pumpAndSettle();
    expect(find.text('Dex'), findsNothing);
    api.health = const Healthy();
    await scrollAndTap(tester, find.text('Retry'));

    expect(tester.getSemantics(find.text('Dex')), isFeature(chosen: true));
    expect(isChosen(tester, 'Move apps to the phone'), isTrue);
  });

  testWidgets('works in a narrow window with large text', (tester) async {
    useNarrowWindowWithLargeText(tester);
    final api = FakeSidecarApi(screens: {pixel.serial: twoScreens});
    await pumpApp(tester, api);

    expect(
      tester.getTopLeft(find.text('Dex')).dx,
      tester.getTopLeft(find.text('Mirror')).dx,
    );
    // An overflow would already have failed the test.
    await scrollAndTap(tester, find.text(secondScreen.name));
    await scrollAndTap(tester, find.text('Low bandwidth'));
    await run(tester);
    await scrollAndTap(tester, find.text('Dex'));
    await scrollAndTap(tester, find.text('Move apps to the phone'));
    await run(tester);

    expect(api.runs.map((run) => run.options), [
      {'screen': '2', 'quality': 'low'},
      {'on-close': 'move'},
    ]);
    await tester.ensureVisible(find.text('Dex was launched.'));
    await tester.pumpAndSettle();
    expect(find.text('Dex was launched.').hitTestable(), findsOneWidget);
  });
}
