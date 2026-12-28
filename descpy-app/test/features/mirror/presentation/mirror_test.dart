import 'dart:async';

import 'package:descpy_app/core/domain/health_report.dart';
import 'package:descpy_app/core/domain/sidecar_exception.dart';
import 'package:descpy_app/core/domain/window_mode.dart';
import 'package:descpy_app/features/mirror/domain/mirror_settings.dart';
import 'package:descpy_app/features/mirror/presentation/mirror_options_section.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../../support/fake_sidecar_api.dart';
import '../../../support/pump_app.dart';

const unhealthy = Unhealthy(
  reason: 'A required component is missing.',
  hint: 'Reinstall descpy.',
);

void main() {
  testWidgets(
    'Mirror is chosen first with saved settings and preserves edits',
    (tester) async {
      final api = FakeSidecarApi(
        mirrorSettings: const MirrorSettings(
          quality: MirrorQuality.low,
          audio: false,
          phoneScreen: PhoneScreen.off,
          windowMode: WindowMode.fullscreen,
        ),
      );
      await pumpApp(tester, api);

      expect(find.text('Screen'), findsOneWidget);
      expect(find.text('Quality'), findsOneWidget);
      // Unlike the card of the mode Audio.
      final options = find.byType(MirrorOptionsSection);
      expect(
        find.descendant(of: options, matching: find.text('Audio')),
        findsOneWidget,
      );
      expect(find.text('Phone screen'), findsOneWidget);
      expect(find.text('Window'), findsOneWidget);
      expect(find.text('Mirror on Pixel 8'), findsOneWidget);

      // Edit Quality to Best, switch to Dex and back: unsaved edit stays.
      await scrollAndTap(tester, find.text('Best'));
      await scrollAndTap(tester, find.text('Dex'));
      expect(find.text('Resolution'), findsOneWidget);
      await scrollAndTap(tester, find.text('Mirror'));

      await scrollAndTap(tester, find.text('Run'));

      expect(api.mirrorRuns, [
        (
          serial: pixel.serial,
          settings: const MirrorSettings(
            displayId: 0,
            quality: MirrorQuality.best,
            audio: false,
            phoneScreen: PhoneScreen.off,
            windowMode: WindowMode.fullscreen,
          ),
        ),
      ]);
      expect(find.text('Mirror was launched.'), findsOneWidget);
    },
  );

  testWidgets(
    'loads device displays, pre-selects saved display, and falls back',
    (tester) async {
      final api = FakeSidecarApi(
        devices: const [pixel, galaxy],
        mirrorSettings: const MirrorSettings(displayId: 2),
        displays: {
          pixel.serial: const [mainDisplay, secondDisplay],
          galaxy.serial: const [mainDisplay],
        },
      );
      await pumpApp(tester, api);

      // Two ready devices and none selected -> Run disabled.
      expect(isButtonEnabled(tester, 'Run'), isFalse);
      expect(find.text('Select a device to run on.'), findsOneWidget);

      // Select Pixel -> loads its two displays and pre-selects saved display 2.
      await scrollAndTap(tester, find.text(pixel.name));
      expect(find.text('Main screen (1080x2400)'), findsOneWidget);
      expect(find.text('Screen 2 (1280x720)'), findsOneWidget);

      await scrollAndTap(tester, find.text('Run'));
      expect(api.mirrorRuns.last.serial, pixel.serial);
      expect(api.mirrorRuns.last.settings.displayId, 2);

      // Select Galaxy (only display 0) -> falls back to Main screen (0).
      await scrollAndTap(tester, find.text(galaxy.name));
      expect(find.text('Mirror was launched.'), findsNothing);
      expect(find.text('Screen 2 (1280x720)'), findsNothing);

      await scrollAndTap(tester, find.text('Run'));
      expect(api.mirrorRuns.last.serial, galaxy.serial);
      expect(api.mirrorRuns.last.settings.displayId, 0);
    },
  );

  testWidgets('handles failed display load, keeps Run enabled, and refreshes', (
    tester,
  ) async {
    final api = FakeSidecarApi(
      displaysError: const SidecarResponseException('device offline'),
    );
    await pumpApp(tester, api);

    expect(find.text("Couldn't load screens from the device."), findsOneWidget);
    expect(find.text('Main screen'), findsOneWidget);
    expect(isButtonEnabled(tester, 'Run'), isTrue);
    expect(api.healthCalls, greaterThanOrEqualTo(2));

    // Clear error and tap Refresh: Screen.
    api
      ..displaysError = null
      ..displays = {
        pixel.serial: const [mainDisplay, secondDisplay],
      };
    await scrollAndTap(tester, find.byTooltip('Refresh: Screen'));

    expect(find.text('Screen 2 (1280x720)'), findsOneWidget);
    expect(find.text("Couldn't load screens from the device."), findsNothing);
  });

  testWidgets('ignores late display response from another device', (
    tester,
  ) async {
    final pixelGate = Completer<void>();
    final api = FakeSidecarApi(
      devices: const [pixel, galaxy],
      displays: {
        pixel.serial: const [mainDisplay, secondDisplay],
        galaxy.serial: const [mainDisplay],
      },
    )..displaysGates[pixel.serial] = pixelGate;
    await pumpApp(tester, api);

    await scrollAndTap(tester, find.text(pixel.name));
    expect(find.text('Loading…'), findsOneWidget);

    // Switch to Galaxy before Pixel's displays arrive.
    await scrollAndTap(tester, find.text(galaxy.name));
    pixelGate.complete();
    await tester.pumpAndSettle();

    expect(find.text('Screen 2 (1280x720)'), findsNothing);
    expect(find.text('Main screen (1080x2400)'), findsOneWidget);
  });

  testWidgets('recovers when Mirror settings fail to load', (tester) async {
    final api = FakeSidecarApi(
      mirrorSettingsError: const SidecarResponseException(
        'storage unavailable',
      ),
    );
    await pumpApp(tester, api);

    expect(find.text("Couldn't load Mirror settings."), findsOneWidget);
    expect(isButtonEnabled(tester, 'Run'), isFalse);
    expect(api.healthCalls, greaterThanOrEqualTo(2));

    api.mirrorSettingsError = null;
    await scrollAndTap(tester, find.text('Try again'));

    expect(find.text('Quality'), findsOneWidget);
    expect(isButtonEnabled(tester, 'Run'), isTrue);
  });

  testWidgets('disables Run when no ready device or while launching', (
    tester,
  ) async {
    final api = FakeSidecarApi(devices: const []);
    await pumpApp(tester, api);

    expect(isButtonEnabled(tester, 'Run'), isFalse);
    expect(find.text('A ready device is needed.'), findsOneWidget);

    api.watch.push(const [pixel]);
    await tester.pumpAndSettle();
    expect(isButtonEnabled(tester, 'Run'), isTrue);

    final gate = Completer<void>();
    api.mirrorRunGate = gate;
    await tester.ensureVisible(find.text('Run'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Run'));
    await tester.pump();

    expect(find.text('Launching…'), findsOneWidget);
    expect(isButtonEnabled(tester, 'Run'), isFalse);

    gate.complete();
    await tester.pumpAndSettle();
    expect(find.text('Mirror was launched.'), findsOneWidget);
    expect(isButtonEnabled(tester, 'Run'), isTrue);
  });

  testWidgets('shows launch error while healthy and clears on mode switch', (
    tester,
  ) async {
    final api = FakeSidecarApi(
      mirrorRunError: const SidecarResponseException('scrcpy unavailable'),
    );
    await pumpApp(tester, api);

    await scrollAndTap(tester, find.text('Run'));

    expect(find.text('scrcpy unavailable'), findsOneWidget);
    expect(isButtonEnabled(tester, 'Run'), isTrue);
    expect(api.healthCalls, greaterThanOrEqualTo(2));

    // Switch to Dex and back clears the old launch result.
    await scrollAndTap(tester, find.text('Dex'));
    await scrollAndTap(tester, find.text('Mirror'));
    expect(find.text('scrcpy unavailable'), findsNothing);
  });

  testWidgets('blocks Run via keyboard when unhealthy', (tester) async {
    final api = FakeSidecarApi(health: unhealthy);
    await pumpApp(tester, api);

    expect(isButtonEnabled(tester, 'Run'), isFalse);
    expect(find.text('descpy has to be ready first.'), findsOneWidget);
    await tester.sendKeyEvent(LogicalKeyboardKey.enter);
    await tester.pumpAndSettle();
    expect(api.mirrorRuns, isEmpty);
  });

  testWidgets('stays usable in a narrow window with 2x text', (tester) async {
    useNarrowWindowWithLargeText(tester);
    final api = FakeSidecarApi(
      displays: {
        pixel.serial: const [mainDisplay, secondDisplay],
      },
    );
    await pumpApp(tester, api);

    await scrollAndTap(tester, find.text('Low bandwidth'));
    await scrollAndTap(tester, find.text('Turn off'));
    await scrollAndTap(tester, find.text('Run'));

    expect(api.mirrorRuns.single.settings.quality, MirrorQuality.low);
    expect(api.mirrorRuns.single.settings.phoneScreen, PhoneScreen.off);
  });
}
