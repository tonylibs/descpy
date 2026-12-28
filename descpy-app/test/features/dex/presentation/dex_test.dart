import 'package:descpy_app/core/domain/sidecar_exception.dart';
import 'package:descpy_app/core/domain/window_mode.dart';
import 'package:descpy_app/features/dex/domain/dex_settings.dart';
import 'package:descpy_app/features/dex/presentation/dex_options_section.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../../support/fake_sidecar_api.dart';
import '../../../support/pump_app.dart';

void main() {
  testWidgets('shows saved Dex settings, preserves edits, and launches Dex', (
    tester,
  ) async {
    final api = FakeSidecarApi(
      devices: const [pixel, galaxy],
      dexSettings: const DexSettings(
        resolution: DexResolution.qhd,
        onClose: DexOnClose.close,
        audio: false,
        windowMode: WindowMode.alwaysOnTop,
      ),
    );
    await pumpApp(tester, api);

    await scrollAndTap(tester, find.text('Dex'));

    expect(find.text('Resolution'), findsOneWidget);
    expect(find.text('When the window closes'), findsOneWidget);
    // Unlike the card of the mode Audio.
    final options = find.byType(DexOptionsSection);
    expect(
      find.descendant(of: options, matching: find.text('Audio')),
      findsOneWidget,
    );
    expect(find.text('Window'), findsOneWidget);
    // Dex never queries device displays.
    expect(api.displaysCalls, isEmpty);

    // Change resolution, switch to Mirror and back -> edit preserved.
    await scrollAndTap(tester, find.text('1280x720'));
    await scrollAndTap(tester, find.text('Mirror'));
    await scrollAndTap(tester, find.text('Dex'));

    await scrollAndTap(tester, find.text(galaxy.name));
    expect(find.text('Dex on Galaxy S23'), findsOneWidget);

    await scrollAndTap(tester, find.text('Run'));

    expect(api.dexRuns, [
      (
        serial: galaxy.serial,
        settings: const DexSettings(
          resolution: DexResolution.hd,
          onClose: DexOnClose.close,
          audio: false,
          windowMode: WindowMode.alwaysOnTop,
        ),
      ),
    ]);
    expect(find.text('Dex was launched.'), findsOneWidget);
  });

  testWidgets('recovers when Dex settings fail to load', (tester) async {
    final api = FakeSidecarApi(
      dexSettingsError: const SidecarResponseException('storage unavailable'),
    );
    await pumpApp(tester, api);

    await scrollAndTap(tester, find.text('Dex'));

    expect(find.text("Couldn't load Dex settings."), findsOneWidget);
    expect(isButtonEnabled(tester, 'Run'), isFalse);
    expect(api.healthCalls, greaterThanOrEqualTo(2));

    api.dexSettingsError = null;
    await scrollAndTap(tester, find.text('Try again'));

    expect(find.text('Resolution'), findsOneWidget);
    expect(isButtonEnabled(tester, 'Run'), isTrue);
  });

  testWidgets('shows Dex launch error while healthy and allows retry', (
    tester,
  ) async {
    final api = FakeSidecarApi(
      dexRunError: const SidecarResponseException('scrcpy unavailable'),
    );
    await pumpApp(tester, api);

    await scrollAndTap(tester, find.text('Dex'));
    await scrollAndTap(tester, find.text('Run'));

    expect(find.text('scrcpy unavailable'), findsOneWidget);
    expect(isButtonEnabled(tester, 'Run'), isTrue);

    api.dexRunError = null;
    await scrollAndTap(tester, find.text('Run'));
    expect(find.text('Dex was launched.'), findsOneWidget);
  });

  testWidgets('stays usable in a narrow window with 2x text', (tester) async {
    useNarrowWindowWithLargeText(tester);
    final api = FakeSidecarApi();
    await pumpApp(tester, api);

    await scrollAndTap(tester, find.text('Dex'));
    await scrollAndTap(tester, find.text('2560x1440'));
    await scrollAndTap(tester, find.text('Close apps'));
    await scrollAndTap(tester, find.text('Run'));

    expect(api.dexRuns.single.settings.resolution, DexResolution.qhd);
    expect(api.dexRuns.single.settings.onClose, DexOnClose.close);
  });
}
