import 'package:descpy_app/core/domain/device.dart';
import 'package:descpy_app/core/domain/sidecar_state.dart';
import 'package:descpy_app/features/mirror/domain/mirror_settings.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';

import 'support/fake_sidecar_api.dart';
import 'support/fake_sidecar_notifier.dart';
import 'support/pump_app.dart';

const galaxy = Device(
  name: 'Galaxy S23',
  serial: 'R5CT1234',
  state: DeviceState.ready,
);

bool hasFocus(WidgetTester tester, String text) {
  final data = tester.getSemantics(find.text(text)).getSemanticsData();
  return data.flagsCollection.isFocused.toBoolOrNull() ?? false;
}

void main() {
  testWidgets('keeps the focus on a mode card that the keyboard chose', (
    tester,
  ) async {
    await pumpApp(tester, FakeSidecarApi());
    await tabTo(tester, 'Dex');

    await tester.sendKeyEvent(LogicalKeyboardKey.enter);
    await tester.pumpAndSettle();

    expect(find.text('Dex on Pixel 8'), findsOneWidget);
    expect(hasFocus(tester, 'Dex'), isTrue);
  });

  testWidgets('returning to a mode keeps edits, loads the saved settings '
      'again and shows no earlier result', (tester) async {
    final api = FakeSidecarApi();
    await pumpApp(tester, api);
    await scrollAndTap(tester, find.text('Low bandwidth'));
    await scrollAndTap(tester, find.text('Run'));
    expect(find.text('Mirror was launched.'), findsOneWidget);
    expect(api.mirrorSettingsCalls, 1);

    api.mirrorSettings = const MirrorSettings(audio: false);
    await scrollAndTap(tester, find.text('Dex'));
    await scrollAndTap(tester, find.text('Mirror'));

    expect(api.mirrorSettingsCalls, 2);
    expect(find.text('Mirror was launched.'), findsNothing);
    await scrollAndTap(tester, find.text('Run'));
    expect(api.mirrorRuns.last.settings.quality, MirrorQuality.low);
    expect(api.mirrorRuns.last.settings.audio, isFalse);
  });

  testWidgets('a restart keeps the selected device and requests nothing '
      'again but health and devices', (tester) async {
    final api = FakeSidecarApi(
      devices: const [pixel, galaxy],
      mirrorSettings: const MirrorSettings(quality: MirrorQuality.low),
    );
    final sidecar = FakeSidecarNotifier(const SidecarRunning());
    await pumpApp(tester, api, sidecar: sidecar);
    await scrollAndTap(tester, find.text(galaxy.name));

    sidecar.become(const SidecarRestarting());
    await tester.pumpAndSettle();
    expect(find.text('Quality'), findsOneWidget);
    expect(isButtonEnabled(tester, 'Run'), isFalse);

    sidecar.become(const SidecarRunning());
    await tester.pumpAndSettle();
    expect(find.text('Mirror on Galaxy S23'), findsOneWidget);
    expect(isButtonEnabled(tester, 'Run'), isTrue);
    expect(api.healthCalls, 2);
    expect(api.mirrorSettingsCalls, 1);
    expect(api.displaysCalls, [galaxy.serial]);
  });
}
