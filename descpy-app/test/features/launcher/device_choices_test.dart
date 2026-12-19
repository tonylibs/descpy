import 'dart:async';

import 'package:descpy_app/core/api/feature.dart';
import 'package:descpy_app/core/api/sidecar_exception.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../support/fake_sidecar_api.dart';
import '../../support/pump_app.dart';
import 'launcher_robot.dart';

void main() {
  testWidgets('come from the device, with the value last used', (tester) async {
    final api = FakeSidecarApi(
      screens: {
        pixel.serial: const DeviceChoices(
          choices: [mainScreen, secondScreen],
          value: '2',
        ),
      },
    );
    await pumpApp(tester, api);

    expect(api.choicesCalls, [pixel.serial]);
    expect(isChosen(tester, secondScreen.name), isTrue);
    await run(tester);
    expect(api.runs.single.options, {'screen': '2', 'quality': 'balanced'});
  });

  testWidgets('fall back to the default on another device', (tester) async {
    final api = FakeSidecarApi(
      devices: const [pixel, galaxy],
      screens: {pixel.serial: twoScreens},
    );
    await pumpApp(tester, api);
    expect(api.choicesCalls, isEmpty);

    await scrollAndTap(tester, find.text('Pixel 8'));
    await scrollAndTap(tester, find.text(secondScreen.name));
    expect(isChosen(tester, secondScreen.name), isTrue);

    await scrollAndTap(tester, find.text('Galaxy S23'));
    expect(find.text(secondScreen.name), findsNothing);
    expect(isChosen(tester, 'Main screen'), isTrue);
    await run(tester);
    expect(api.runs.single.serial, galaxy.serial);
    expect(api.runs.single.options['screen'], '0');
  });

  testWidgets('ignore a late answer for another device', (tester) async {
    final api = FakeSidecarApi(
      devices: const [pixel, galaxy],
      screens: {pixel.serial: twoScreens},
    )..choicesGates = {pixel.serial: Completer()};
    await pumpApp(tester, api);
    await scrollAndTap(tester, find.text('Pixel 8'));
    await scrollAndTap(tester, find.text('Galaxy S23'));

    api.choicesGates[pixel.serial]!.complete();
    await tester.pumpAndSettle();

    expect(api.choicesCalls, [pixel.serial, galaxy.serial]);
    expect(find.text(secondScreen.name), findsNothing);
  });

  testWidgets('do not hold up a run while loading', (tester) async {
    final api = FakeSidecarApi(screens: {pixel.serial: twoScreens})
      ..choicesGates = {pixel.serial: Completer()};
    await pumpApp(tester, api);
    expect(isChosen(tester, 'Main screen'), isTrue);
    expect(find.text('Loading…'), findsOneWidget);

    await run(tester);
    expect(api.runs.single.options['screen'], '0');

    api.choicesGates[pixel.serial]!.complete();
    await tester.pumpAndSettle();
    expect(find.text('Loading…'), findsNothing);
    expect(find.text(secondScreen.name), findsOneWidget);
  });

  testWidgets('can be loaded again after a failure', (tester) async {
    final api = FakeSidecarApi(screens: {pixel.serial: twoScreens})
      ..choicesError = const SidecarResponseException('scrcpy displays failed');
    await pumpApp(tester, api);

    expect(find.text(screensFailedText), findsOneWidget);
    expect(find.textContaining('scrcpy'), findsNothing);
    expect(isChosen(tester, 'Main screen'), isTrue);
    expect(isButtonEnabled(tester, 'Run'), isTrue);
    expect(api.healthCalls, 2);

    api.choicesError = null;
    await scrollAndTap(tester, find.byTooltip('Refresh: Screen'));
    expect(find.text(screensFailedText), findsNothing);
    expect(find.text(secondScreen.name), findsOneWidget);
  });

  testWidgets('are found by a refresh, which keeps the choice', (tester) async {
    final api = FakeSidecarApi(screens: {pixel.serial: twoScreens});
    await pumpApp(tester, api);
    await scrollAndTap(tester, find.text(secondScreen.name));

    api.screens = {
      pixel.serial: const DeviceChoices(
        choices: [
          mainScreen,
          secondScreen,
          Choice(value: '3', name: 'Screen 3'),
        ],
        value: '0',
      ),
    };
    await scrollAndTap(tester, find.byTooltip('Refresh: Screen'));

    expect(find.text('Screen 3'), findsOneWidget);
    expect(isChosen(tester, secondScreen.name), isTrue);
  });
}
