import 'dart:async';

import 'package:descpy_app/core/application/device_monitor.dart';
import 'package:descpy_app/core/domain/device.dart';
import 'package:descpy_app/core/domain/health_report.dart';
import 'package:descpy_app/core/domain/sidecar_exception.dart';
import 'package:descpy_app/core/domain/sidecar_state.dart';
import 'package:descpy_app/features/mirror/domain/mirror_settings.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../../support/fake_app_sidecar.dart';
import '../../../support/fake_sidecar_api.dart';
import '../../../support/pump_app.dart';

const serviceDown = "descpy service isn't running";
const explanations = {
  SidecarFailure.filesMissing:
      "Some of descpy's files are missing. Extract the whole download again, "
      'and keep its folders together.',
  SidecarFailure.couldNotStart:
      "It couldn't start. Try again. If that doesn't help, restart your "
      'computer.',
  SidecarFailure.keptStopping:
      "It stopped several times. Try again. If that doesn't help, restart "
      'descpy.',
};
const tablet = Device(
  name: 'Tablet',
  serial: 'T4BL3T',
  state: DeviceState.ready,
);

/// What the app sees when its running sidecar is killed.
Future<void> crash(
  WidgetTester tester,
  FakeSidecarApi api,
  FakeSidecar sidecar,
) async {
  api.devicesError = const SidecarUnreachableException();
  api.watch.end();
  sidecar.become(const SidecarRestarting());
  await tester.pumpAndSettle();
}

/// The sidecar answers again, and the app reconnects.
Future<void> recover(
  WidgetTester tester,
  FakeSidecarApi api,
  FakeSidecar sidecar,
) async {
  api.devicesError = null;
  sidecar.become(const SidecarRunning());
  await tester.pump(deviceReconnectDelay);
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('shows Starting until the sidecar runs, then Checking', (
    tester,
  ) async {
    final api = FakeSidecarApi()..healthGate = Completer();
    final sidecar = FakeSidecar();
    await pumpApp(tester, api, sidecar: sidecar);

    expect(find.text('Starting…'), findsOneWidget);
    expect(find.text("Can't mirror devices"), findsNothing);
    expect(find.text(serviceDown), findsNothing);
    expect(isButtonEnabled(tester, 'Run'), isFalse);
    expect(api.healthCalls + api.devicesCalls + api.mirrorSettingsCalls, 0);

    sidecar.become(const SidecarRunning());
    await tester.pumpAndSettle();
    expect(find.text('Checking…'), findsOneWidget);

    api.healthGate!.complete();
    await tester.pumpAndSettle();
    expect(find.text('Ready'), findsOneWidget);
    expect(isButtonEnabled(tester, 'Run'), isTrue);
  });

  group('restart', () {
    testWidgets('keeps the page and blocks actions', (tester) async {
      final api = FakeSidecarApi(devices: [pixel, tablet]);
      final sidecar = FakeSidecar(const SidecarRunning());
      await pumpApp(tester, api, sidecar: sidecar);
      await scrollAndTap(tester, find.text('Tablet'));
      await scrollAndTap(tester, find.text('Dex'));
      expect(find.text('Dex on Tablet'), findsOneWidget);
      // Back to the header, which choosing a mode scrolled away.
      await tester.ensureVisible(find.text('descpy', skipOffstage: false));

      await crash(tester, api, sidecar);

      // In the header and next to the title of the list.
      expect(find.text('Reconnecting…'), findsNWidgets(2));
      expect(find.text('Ready'), findsNothing);
      expect(find.text('Pixel 8'), findsOneWidget);
      expect(find.text('Tablet'), findsOneWidget);
      expect(isButtonEnabled(tester, 'Run'), isFalse);

      await recover(tester, api, sidecar);

      expect(find.text('Reconnecting…'), findsNothing);
      expect(find.text('Ready'), findsOneWidget);
      expect(find.text('Dex on Tablet'), findsOneWidget);
      expect(isButtonEnabled(tester, 'Run'), isTrue);
    });

    testWidgets('keeps options that were not used yet', (tester) async {
      final api = FakeSidecarApi();
      final sidecar = FakeSidecar(const SidecarRunning());
      await pumpApp(tester, api, sidecar: sidecar);
      await scrollAndTap(tester, find.text('Low bandwidth'));

      await crash(tester, api, sidecar);
      expect(find.text('Low bandwidth'), findsOneWidget);

      await recover(tester, api, sidecar);
      await scrollAndTap(tester, find.text('Run'));
      expect(api.mirrorRuns.single.settings.quality, MirrorQuality.low);
    });

    testWidgets('lists the devices again after a refresh meanwhile', (
      tester,
    ) async {
      final api = FakeSidecarApi();
      final sidecar = FakeSidecar(const SidecarRunning());
      await pumpApp(tester, api, sidecar: sidecar);
      await crash(tester, api, sidecar);

      await tapRefresh(tester);
      expect(find.text(serviceDown), findsNothing);

      await recover(tester, api, sidecar);
      expect(find.text('Pixel 8'), findsOneWidget);
    });

    testWidgets('keeps an earlier problem visible', (tester) async {
      final api = FakeSidecarApi(
        health: const Unhealthy(reason: 'Some reason.', hint: 'Some hint.'),
      );
      final sidecar = FakeSidecar(const SidecarRunning());
      await pumpApp(tester, api, sidecar: sidecar);

      sidecar.become(const SidecarRestarting());
      await tester.pumpAndSettle();

      expect(find.text('Reconnecting…'), findsOneWidget);
      expect(find.text('Some reason.'), findsOneWidget);
    });

    testWidgets('checks health again after an action that failed', (
      tester,
    ) async {
      final api = FakeSidecarApi(
        mirrorRunError: const SidecarUnreachableException(),
      )..mirrorRunGate = Completer();
      final sidecar = FakeSidecar(const SidecarRunning());
      await pumpApp(tester, api, sidecar: sidecar);
      await scrollAndTap(tester, find.text('Run'));

      await crash(tester, api, sidecar);
      api.mirrorRunGate!.complete();
      await tester.pumpAndSettle();
      // The header may be scrolled away.
      expect(find.text('Reconnecting…', skipOffstage: false), findsNWidgets(2));
      expect(api.healthCalls, 1);

      await recover(tester, api, sidecar);
      expect(api.healthCalls, 2);
      expect(find.text('Ready', skipOffstage: false), findsOneWidget);
    });
  });

  group('failure', () {
    for (final MapEntry(key: reason, value: text) in explanations.entries) {
      testWidgets('explains ${reason.name}', (tester) async {
        await pumpApp(
          tester,
          FakeSidecarApi(),
          sidecar: FakeSidecar(SidecarFailed(reason)),
        );

        expect(find.text(serviceDown), findsOneWidget);
        expect(find.text(text), findsOneWidget);
        expect(find.text('Devices'), findsNothing);
        expect(isButtonEnabled(tester, 'Retry'), isTrue);
        await expectLater(tester, meetsGuideline(textContrastGuideline));
      });

      testWidgets('keeps ${reason.name} usable in a narrow window', (
        tester,
      ) async {
        useNarrowWindowWithLargeText(tester);
        final sidecar = FakeSidecar(SidecarFailed(reason));
        await pumpApp(tester, FakeSidecarApi(), sidecar: sidecar);

        // An overflow would already have failed the test.
        await scrollAndTap(tester, find.text('Retry'));

        expect(sidecar.countStartsAgain(), 1);
      });
    }

    testWidgets('is announced to screen readers with its explanation', (
      tester,
    ) async {
      const reason = SidecarFailure.couldNotStart;
      await pumpApp(
        tester,
        FakeSidecarApi(),
        sidecar: FakeSidecar(const SidecarFailed(reason)),
      );

      expect(
        tester.getSemantics(find.text(serviceDown)),
        isSemantics(
          isLiveRegion: true,
          label: '$serviceDown\n${explanations[reason]}',
        ),
      );
    });

    testWidgets('replaces the page when the app gives up restarting', (
      tester,
    ) async {
      final api = FakeSidecarApi();
      final sidecar = FakeSidecar(const SidecarRunning());
      await pumpApp(tester, api, sidecar: sidecar);
      await crash(tester, api, sidecar);

      sidecar.become(const SidecarFailed(SidecarFailure.keptStopping));
      await tester.pumpAndSettle();

      expect(find.text(serviceDown), findsOneWidget);
      expect(find.text('Pixel 8'), findsNothing);
      expect(find.text('Reconnecting…'), findsNothing);
    });

    testWidgets('goes from Retry through Starting to Ready', (tester) async {
      final api = FakeSidecarApi();
      final sidecar = FakeSidecar(
        const SidecarFailed(SidecarFailure.couldNotStart),
      );
      await pumpApp(tester, api, sidecar: sidecar);

      await tester.tap(find.text('Retry'));
      await tester.pumpAndSettle();
      expect(find.text('Starting…'), findsOneWidget);
      expect(find.text(serviceDown), findsNothing);
      expect(sidecar.countStartsAgain(), 1);

      // The old error must not come back while health is checked.
      api.healthGate = Completer();
      sidecar.become(const SidecarRunning());
      await tester.pumpAndSettle();
      expect(find.text('Checking…'), findsOneWidget);
      expect(find.text(serviceDown), findsNothing);

      api.healthGate!.complete();
      await tester.pumpAndSettle();
      expect(find.text('Ready'), findsOneWidget);
    });

    testWidgets('starts a sidecar again that runs without answering', (
      tester,
    ) async {
      final api = FakeSidecarApi(
        healthError: const SidecarUnreachableException(),
      );
      final sidecar = FakeSidecar(const SidecarRunning());
      await pumpApp(tester, api, sidecar: sidecar);
      expect(find.text(serviceDown), findsOneWidget);

      await tester.tap(find.text('Retry'));
      await tester.pumpAndSettle();

      expect(sidecar.countStartsAgain(), 1);
      expect(find.text('Starting…'), findsOneWidget);
    });

    testWidgets('is not what Retry in the banner is about', (tester) async {
      final api = FakeSidecarApi(
        health: const Unhealthy(reason: 'r', hint: 'h'),
      );
      final sidecar = FakeSidecar(const SidecarRunning());
      await pumpApp(tester, api, sidecar: sidecar);

      await tester.tap(find.text('Retry'));
      await tester.pumpAndSettle();

      expect(sidecar.countStartsAgain(), 0);
      expect(api.healthCalls, 2);
    });
  });
}
