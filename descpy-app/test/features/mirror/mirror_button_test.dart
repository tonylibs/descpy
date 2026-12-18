import 'dart:async';

import 'package:descpy_app/core/api/device.dart';
import 'package:descpy_app/core/api/health_report.dart';
import 'package:descpy_app/core/api/sidecar_exception.dart';
import 'package:descpy_app/core/health/health_providers.dart';
import 'package:descpy_app/features/devices/device_tile.dart';
import 'package:descpy_app/features/mirror/mirror_button.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../support/fake_sidecar_api.dart';
import '../../support/pump_app.dart';

void main() {
  testWidgets('reports a launched mirror', (tester) async {
    final api = FakeSidecarApi();
    await pumpApp(tester, api);
    expect(find.text('launched'), findsNothing);

    await tester.tap(find.text('Mirror'));
    await tester.pumpAndSettle();

    expect(api.mirroredSerials, ['1A2B3C4D']);
    expect(api.healthCalls, 1);
    expect(find.text('launched'), findsOneWidget);
  });

  testWidgets('mirrors the device of its row and shows the result there', (
    tester,
  ) async {
    final api = FakeSidecarApi(
      devices: const [
        pixel,
        Device(
          name: 'Galaxy S23',
          serial: 'R5CT1234',
          state: DeviceState.ready,
        ),
      ],
    );
    await pumpApp(tester, api);

    await tester.tap(find.text('Mirror').last);
    await tester.pumpAndSettle();

    expect(api.mirroredSerials, ['R5CT1234']);
    expect(find.text('launched'), findsOneWidget);
    expect(
      find.descendant(
        of: find.widgetWithText(DeviceTile, 'Galaxy S23'),
        matching: find.text('launched'),
      ),
      findsOneWidget,
    );
  });

  testWidgets('keeps the error of a failed launch while still healthy', (
    tester,
  ) async {
    final api = FakeSidecarApi(
      mirrorError: const SidecarResponseException('launch failed'),
    );
    await pumpApp(tester, api);

    await tester.tap(find.text('Mirror'));
    await tester.pumpAndSettle();

    expect(api.healthCalls, 2);
    expect(find.text('Ready'), findsOneWidget);
    expect(find.text('launch failed'), findsOneWidget);
    expect(isButtonEnabled(tester, 'Mirror'), isTrue);
  });

  testWidgets('shows that the service stopped after a failed launch', (
    tester,
  ) async {
    final api = FakeSidecarApi();
    await pumpApp(tester, api);

    const unreachable = SidecarUnreachableException();
    api
      ..mirrorError = unreachable
      ..healthError = unreachable;
    await tester.tap(find.text('Mirror'));
    await tester.pumpAndSettle();
    expect(find.text("descpy service isn't running"), findsOneWidget);

    api.healthError = null;
    await tester.tap(find.text('Retry'));
    await tester.pumpAndSettle();

    expect(find.text('Ready'), findsOneWidget);
    expect(find.text(unreachable.message), findsNothing);
  });

  testWidgets('replaces the launch error with the banner when unhealthy', (
    tester,
  ) async {
    final api = FakeSidecarApi();
    await pumpApp(tester, api);

    api
      ..mirrorError = const SidecarResponseException('scrcpy unavailable')
      ..health = const Unhealthy(reason: 'r', hint: 'h');
    await tester.tap(find.text('Mirror'));
    await tester.pumpAndSettle();

    expect(find.text('Issue'), findsOneWidget);
    expect(find.text('scrcpy unavailable'), findsNothing);
  });

  testWidgets('ignores the result of a launch that readiness changed during', (
    tester,
  ) async {
    final api = FakeSidecarApi()..mirrorGate = Completer();
    await pumpApp(tester, api);
    await tester.tap(find.text('Mirror'));
    await tester.pump();
    expect(find.text('launching…'), findsOneWidget);
    expect(isButtonEnabled(tester, 'Mirror'), isFalse);

    api.health = const Unhealthy(reason: 'r', hint: 'h');
    ProviderScope.containerOf(tester.element(find.byType(MirrorButton)))
        .invalidate(healthProvider);
    await tester.pumpAndSettle();
    api.mirrorGate!.complete();
    await tester.pumpAndSettle();

    expect(find.text('Issue'), findsOneWidget);
    expect(find.text('launched'), findsNothing);
    expect(find.text('Mirror'), findsNothing);
  });

  for (final (name, key) in [
    ('Enter', LogicalKeyboardKey.enter),
    ('Space', LogicalKeyboardKey.space),
  ]) {
    testWidgets('opens a mirror with Tab and $name', (tester) async {
      final api = FakeSidecarApi();
      await pumpApp(tester, api);

      // Refresh and the device row come first.
      await tester.sendKeyEvent(LogicalKeyboardKey.tab);
      await tester.sendKeyEvent(LogicalKeyboardKey.tab);
      await tester.sendKeyEvent(LogicalKeyboardKey.tab);
      await tester.sendKeyEvent(key);
      await tester.pumpAndSettle();

      expect(api.mirroredSerials, [pixel.serial]);
    });

    testWidgets('ignores Tab and $name while not ready', (tester) async {
      final api = FakeSidecarApi()..healthGate = Completer();
      await pumpApp(tester, api);

      for (var i = 0; i < 3; i++) {
        await tester.sendKeyEvent(LogicalKeyboardKey.tab);
      }
      await tester.sendKeyEvent(key);
      await tester.pumpAndSettle();

      expect(api.mirroredSerials, isEmpty);
    });
  }

  testWidgets('keeps the launch control usable in a narrow window', (
    tester,
  ) async {
    useNarrowWindowWithLargeText(tester);
    await pumpApp(tester, FakeSidecarApi());

    // The page is taller than this window, so scroll as a user would.
    await tester.ensureVisible(find.text('Mirror'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Mirror'));
    await tester.pumpAndSettle();
    await tester.ensureVisible(find.text('launched'));
    await tester.pumpAndSettle();

    // An overflow would already have failed the test.
    expect(find.text('launched').hitTestable(), findsOneWidget);
    expect(
      tester.getTopLeft(find.text('launched')).dy,
      greaterThan(tester.getBottomLeft(find.text('Mirror')).dy),
    );
  });
}
