import 'dart:async';

import 'package:descpy_app/core/api/sidecar_exception.dart';
import 'package:descpy_app/core/health/health_providers.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../support/fake_sidecar_api.dart';
import '../../support/pump_app.dart';
import 'launcher_robot.dart';

const launched = 'Mirror was launched.';

void main() {
  group('running', () {
    testWidgets('uses the only ready device without a selection', (
      tester,
    ) async {
      final api = FakeSidecarApi(devices: const [offline, pixel]);
      await pumpApp(tester, api);
      expect(find.text('Mirror on Pixel 8'), findsOneWidget);

      await run(tester);

      final request = api.runs.single;
      expect(request.featureId, 'mirror');
      expect(request.serial, pixel.serial);
      expect(request.options, {'screen': '0', 'quality': 'balanced'});
      expect(api.healthCalls, 1);
      expect(find.text(launched), findsOneWidget);
    });

    testWidgets('asks to select one of several devices', (tester) async {
      final api = FakeSidecarApi(devices: const [pixel, galaxy]);
      await pumpApp(tester, api);
      expect(isButtonEnabled(tester, 'Run'), isFalse);
      expect(find.text(severalText), findsOneWidget);

      await scrollAndTap(tester, find.text('Galaxy S23'));
      expect(find.text(severalText), findsNothing);
      expect(find.text('Mirror on Galaxy S23'), findsOneWidget);
      await run(tester);
      expect(api.runs.single.serial, galaxy.serial);
    });

    testWidgets('needs a ready device', (tester) async {
      final api = FakeSidecarApi(devices: const [offline]);
      await pumpApp(tester, api);
      expect(isButtonEnabled(tester, 'Run'), isFalse);
      expect(find.text(noDeviceText), findsOneWidget);

      api.watch.push(const [offline, pixel]);
      await tester.pumpAndSettle();
      expect(find.text(noDeviceText), findsNothing);
      expect(isButtonEnabled(tester, 'Run'), isTrue);
    });

    for (final key in [LogicalKeyboardKey.enter, LogicalKeyboardKey.space]) {
      testWidgets('ignores ${key.keyLabel} while descpy is not ready', (
        tester,
      ) async {
        final api = FakeSidecarApi(health: unhealthy);
        await pumpApp(tester, api);
        expect(isButtonEnabled(tester, 'Run'), isFalse);
        expect(find.text(notReadyText), findsOneWidget);

        for (var i = 0; i < 5; i++) {
          await tester.sendKeyEvent(LogicalKeyboardKey.tab);
          await tester.sendKeyEvent(key);
          await tester.pumpAndSettle();
        }

        expect(api.runs, isEmpty);
      });
    }

    testWidgets('waits for the launch before the next one', (tester) async {
      final api = FakeSidecarApi()..runGate = Completer();
      await pumpApp(tester, api);

      await run(tester);
      expect(find.text('Launching…'), findsOneWidget);
      expect(isButtonEnabled(tester, 'Run'), isFalse);

      api.runGate!.complete();
      await tester.pumpAndSettle();
      expect(isButtonEnabled(tester, 'Run'), isTrue);
    });
  });

  group('the result', () {
    testWidgets('is the error of a failed launch while still healthy', (
      tester,
    ) async {
      final api = FakeSidecarApi()
        ..runError = const SidecarResponseException('launch failed');
      await pumpApp(tester, api);

      await run(tester);

      expect(api.healthCalls, 2);
      expect(find.text('launch failed'), findsOneWidget);
      expect(isButtonEnabled(tester, 'Run'), isTrue);
    });

    testWidgets('is replaced when the service stopped', (tester) async {
      const unreachable = SidecarUnreachableException();
      final api = FakeSidecarApi();
      await pumpApp(tester, api);

      api
        ..runError = unreachable
        ..healthError = unreachable;
      await run(tester);
      expect(find.text("descpy service isn't running"), findsOneWidget);

      api.healthError = null;
      await scrollAndTap(tester, find.text('Retry'));
      expect(find.text(unreachable.message), findsNothing);
    });

    testWidgets('is replaced by the banner when unhealthy', (tester) async {
      final api = FakeSidecarApi();
      await pumpApp(tester, api);

      api
        ..runError = const SidecarResponseException('scrcpy unavailable')
        ..health = unhealthy;
      await run(tester);

      expect(find.text('Issue'), findsOneWidget);
      expect(find.text('scrcpy unavailable'), findsNothing);
    });

    testWidgets('is ignored when readiness changed meanwhile', (tester) async {
      final api = FakeSidecarApi()..runGate = Completer();
      await pumpApp(tester, api);
      await run(tester);

      api.health = unhealthy;
      container(tester).invalidate(healthProvider);
      await tester.pumpAndSettle();
      api.runGate!.complete();
      await tester.pumpAndSettle();

      expect(find.text('Issue'), findsOneWidget);
      expect(find.text(launched), findsNothing);
    });

    testWidgets('disappears with another feature', (tester) async {
      await pumpApp(tester, FakeSidecarApi());
      await run(tester);
      expect(find.text(launched), findsOneWidget);

      await scrollAndTap(tester, find.text('Dex'));
      expect(find.textContaining('was launched'), findsNothing);
    });

    testWidgets('disappears with another device, but not another option', (
      tester,
    ) async {
      final api = FakeSidecarApi(devices: const [pixel, galaxy]);
      await pumpApp(tester, api);
      await scrollAndTap(tester, find.text('Pixel 8'));
      await run(tester);
      await scrollAndTap(tester, find.text('Best'));
      expect(find.text(launched), findsOneWidget);

      await scrollAndTap(tester, find.text('Galaxy S23'));
      expect(find.text(launched), findsNothing);
    });

    testWidgets('is announced to screen readers', (tester) async {
      await pumpApp(tester, FakeSidecarApi());
      await run(tester);
      expect(
        tester.getSemantics(find.text(launched)),
        isSemantics(isLiveRegion: true),
      );
    });
  });
}
