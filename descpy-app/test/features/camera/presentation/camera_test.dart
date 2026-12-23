import 'dart:async';

import 'package:descpy_app/app_mode.dart';
import 'package:descpy_app/core/domain/device.dart';
import 'package:descpy_app/core/domain/health_report.dart';
import 'package:descpy_app/core/domain/sidecar_exception.dart';
import 'package:descpy_app/features/camera/domain/camera_settings.dart';
import 'package:flutter/semantics.dart';
import 'package:flutter/services.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../../support/fake_sidecar_api.dart';
import '../../../support/pump_app.dart';

const android14 = Device(
  name: 'Galaxy S23',
  serial: 'R5CT1234',
  state: DeviceState.ready,
  androidVersion: '14',
  apiLevel: 34,
);
const android11 = Device(
  name: 'Moto G',
  serial: '5E6F',
  state: DeviceState.ready,
  androidVersion: '11',
  apiLevel: 30,
);
const unhealthy = Unhealthy(
  reason: 'A required component is missing.',
  hint: 'Reinstall descpy.',
);
const failure =
    "The camera couldn't be opened. Close other apps that use the camera or "
    'choose a lower quality, then try again.';
const tooOld = 'Needs Android 12 or later. This phone has Android 11.';
const opened = 'Camera was opened.';

final cameraCard = find.byKey(const ValueKey(AppMode.camera));

Finder inCard(String text) =>
    find.descendant(of: cameraCard, matching: find.text(text));

Future<void> chooseCamera(WidgetTester tester) =>
    scrollAndTap(tester, inCard('Camera'));

/// What a screen reader gets for the mode card.
SemanticsData cardSemantics(WidgetTester tester) =>
    tester.getSemantics(inCard('Camera')).getSemanticsData();

void main() {
  testWidgets('shows saved settings, keeps edits, and opens the camera', (
    tester,
  ) async {
    final api = FakeSidecarApi(
      devices: const [android14],
      cameraSettings: const CameraSettings(
        facing: CameraFacing.front,
        quality: CameraQuality.hd,
        rotation: CameraRotation.clockwise,
        microphone: true,
      ),
    );
    await pumpApp(tester, api);
    await chooseCamera(tester);

    for (final label in ['Quality', 'Rotation', 'Phone microphone']) {
      expect(find.text(label), findsOneWidget);
    }
    expect(find.text('Camera on Galaxy S23'), findsOneWidget);
    expect(api.displaysCalls, hasLength(1), reason: 'only Mirror asks');

    await scrollAndTap(tester, find.text('1440p'));
    await scrollAndTap(tester, find.text('Mirror'));
    await chooseCamera(tester);
    await scrollAndTap(tester, find.text('Open camera'));

    expect(api.cameraRuns, [
      (
        serial: android14.serial,
        settings: const CameraSettings(
          facing: CameraFacing.front,
          quality: CameraQuality.qhd,
          rotation: CameraRotation.clockwise,
          microphone: true,
        ),
      ),
    ]);
    expect(find.text(opened), findsOneWidget);
  });

  testWidgets('every option can be changed', (tester) async {
    final api = FakeSidecarApi();
    await pumpApp(tester, api);
    await chooseCamera(tester);

    for (final option in ['Front', '720p', '270°', 'On']) {
      await scrollAndTap(tester, find.text(option));
    }
    await scrollAndTap(tester, find.text('Open camera'));

    expect(
      api.cameraRuns.single.settings,
      const CameraSettings(
        facing: CameraFacing.front,
        quality: CameraQuality.hd,
        rotation: CameraRotation.counterclockwise,
        microphone: true,
      ),
    );
  });

  testWidgets('recovers when Camera settings fail to load', (tester) async {
    final api = FakeSidecarApi(
      cameraSettingsError: const SidecarResponseException(
        'storage unavailable',
      ),
    );
    await pumpApp(tester, api);
    final healthCalls = api.healthCalls;
    await chooseCamera(tester);

    expect(find.text("Couldn't load Camera settings."), findsOneWidget);
    expect(isButtonEnabled(tester, 'Open camera'), isFalse);
    expect(api.healthCalls, greaterThan(healthCalls));

    api.cameraSettingsError = null;
    await scrollAndTap(tester, find.text('Try again'));

    expect(find.text('Rotation'), findsOneWidget);
    expect(isButtonEnabled(tester, 'Open camera'), isTrue);
  });

  testWidgets('says that settings are loading', (tester) async {
    final gate = Completer<void>();
    final api = FakeSidecarApi()..cameraSettingsGate = gate;
    await pumpApp(tester, api);
    await chooseCamera(tester);

    expect(find.text('Loading Camera settings…'), findsOneWidget);
    expect(isButtonEnabled(tester, 'Open camera'), isFalse);

    gate.complete();
    await tester.pumpAndSettle();
    expect(find.text('Rotation'), findsOneWidget);
  });

  testWidgets('explains the camera window, also to screen readers', (
    tester,
  ) async {
    await pumpApp(tester, FakeSidecarApi());
    expect(find.text('Zoom in or out'), findsNothing);
    await chooseCamera(tester);

    for (final (keys, effect) in [
      ('Left Alt + Up or Down arrow', 'Zoom in or out'),
      ('Left Alt + T', 'Turn the flashlight on'),
      ('Left Alt + Shift + T', 'Turn the flashlight off'),
    ]) {
      // One node, so that the keys and what they do are read together.
      expect(find.bySemanticsLabel('$keys\n$effect'), findsOneWidget);
    }
    expect(
      find.bySemanticsLabel(RegExp("doesn't list the phone as a webcam.*OBS")),
      findsOneWidget,
    );
  });

  testWidgets('says that it is opening, and waits', (tester) async {
    final gate = Completer<void>();
    final api = FakeSidecarApi()..cameraRunGate = gate;
    await pumpApp(tester, api);
    await chooseCamera(tester);
    await tester.ensureVisible(find.text('Open camera'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Open camera'));
    await tester.pump(const Duration(seconds: 12));

    expect(find.text('Opening camera…'), findsOneWidget);
    expect(isButtonEnabled(tester, 'Open camera'), isFalse);

    gate.complete();
    await tester.pumpAndSettle();
    expect(find.text(opened), findsOneWidget);
    expect(isButtonEnabled(tester, 'Open camera'), isTrue);
  });

  testWidgets('shows why it failed, and retries with edited settings', (
    tester,
  ) async {
    final api = FakeSidecarApi(
      cameraRunError: const SidecarResponseException(failure),
    );
    await pumpApp(tester, api);
    await chooseCamera(tester);
    final healthCalls = api.healthCalls;
    await scrollAndTap(tester, find.text('Open camera'));

    expect(find.text(failure), findsOneWidget);
    expect(api.healthCalls, greaterThan(healthCalls));

    await scrollAndTap(tester, find.text('720p'));
    expect(find.text(failure), findsOneWidget);
    api.cameraRunError = null;
    await scrollAndTap(tester, find.text('Retry'));

    expect(api.cameraRuns.last.settings.quality, CameraQuality.hd);
    expect(find.text(opened), findsOneWidget);
    expect(find.text('Retry'), findsNothing);
  });

  testWidgets('clears the result when mode, device or readiness changes', (
    tester,
  ) async {
    final api = FakeSidecarApi(devices: const [pixel, android14]);
    await pumpApp(tester, api);
    await chooseCamera(tester);

    expect(isButtonEnabled(tester, 'Open camera'), isFalse);
    expect(find.text('Select a device to run on.'), findsOneWidget);

    Future<void> open() async {
      await scrollAndTap(tester, find.text('Open camera'));
      expect(find.text(opened), findsOneWidget);
    }

    await scrollAndTap(tester, find.text(pixel.name));
    await open();
    await scrollAndTap(tester, find.text(android14.name));
    expect(find.text(opened), findsNothing);

    await open();
    await scrollAndTap(tester, find.text('Dex'));
    await chooseCamera(tester);
    expect(find.text(opened), findsNothing);

    await open();
    api.cameraRunError = const SidecarResponseException('scrcpy unavailable');
    api.health = unhealthy;
    await scrollAndTap(tester, find.text('Open camera'));
    expect(find.text('scrcpy unavailable'), findsNothing);
    expect(isButtonEnabled(tester, 'Open camera'), isFalse);
    expect(find.text('descpy has to be ready first.'), findsOneWidget);

    final runs = api.cameraRuns.length;
    await tester.sendKeyEvent(LogicalKeyboardKey.enter);
    await tester.sendKeyEvent(LogicalKeyboardKey.space);
    await tester.pumpAndSettle();
    expect(api.cameraRuns, hasLength(runs));
  });

  testWidgets('needs a ready device', (tester) async {
    await pumpApp(tester, FakeSidecarApi(devices: const []));
    await chooseCamera(tester);

    expect(isButtonEnabled(tester, 'Open camera'), isFalse);
    expect(find.text('A ready device is needed.'), findsOneWidget);
  });

  testWidgets('works with the keyboard', (tester) async {
    final api = FakeSidecarApi();
    await pumpApp(tester, api);

    await tabTo(tester, AppMode.camera.description);
    await tester.sendKeyEvent(LogicalKeyboardKey.enter);
    await tester.pumpAndSettle();
    await tabTo(tester, 'Open camera');
    await tester.sendKeyEvent(LogicalKeyboardKey.enter);
    await tester.pumpAndSettle();

    expect(api.cameraRuns, hasLength(1));
  });

  testWidgets("can't be selected for Android 11", (tester) async {
    await pumpApp(tester, FakeSidecarApi(devices: const [android11]));

    expect(inCard(tooOld), findsOneWidget);
    expect(cardSemantics(tester).label, contains(tooOld));
    expect(cardSemantics(tester).hasAction(SemanticsAction.tap), isFalse);

    await chooseCamera(tester);
    expect(find.text('Open camera'), findsNothing);

    for (var i = 0; i < 15; i++) {
      await tester.sendKeyEvent(LogicalKeyboardKey.tab);
      await tester.pumpAndSettle();
      final isFocused = cardSemantics(tester).flagsCollection.isFocused;
      expect(isFocused.toBoolOrNull(), isNot(true));
    }
  });

  testWidgets('stays selected when an older phone is chosen', (tester) async {
    final api = FakeSidecarApi(devices: const [android14, android11]);
    await pumpApp(tester, api);
    await scrollAndTap(tester, find.text(android14.name));
    await chooseCamera(tester);
    expect(isButtonEnabled(tester, 'Open camera'), isTrue);

    await scrollAndTap(tester, find.text(android11.name));

    expect(find.text('Rotation'), findsOneWidget);
    expect(
      cardSemantics(tester).flagsCollection.isSelected.toBoolOrNull(),
      isTrue,
    );
    expect(isButtonEnabled(tester, 'Open camera'), isFalse);
    // On the card, and next to the button.
    expect(find.text(tooOld), findsNWidgets(2));
  });

  testWidgets('can be opened when the version is unknown', (tester) async {
    final api = FakeSidecarApi(devices: const [pixel]);
    await pumpApp(tester, api);
    await chooseCamera(tester);
    await scrollAndTap(tester, find.text('Open camera'));

    expect(api.cameraRuns, hasLength(1));
  });

  testWidgets('no mode card is alone in a row', (tester) async {
    addTearDown(tester.view.reset);
    tester.view.devicePixelRatio = 1;
    double top(AppMode mode) =>
        tester.getTopLeft(find.byKey(ValueKey(mode))).dy;

    for (final (width, rows) in [(1000.0, 2), (600.0, 2), (400.0, 4)]) {
      tester.view.physicalSize = Size(width, 900);
      await pumpApp(tester, FakeSidecarApi());
      final tops = {for (final mode in AppMode.values) top(mode)};
      expect(tops, hasLength(rows), reason: 'width $width');
    }
  });

  testWidgets('stays usable in a narrow window with 2x text', (tester) async {
    useNarrowWindowWithLargeText(tester);
    final api = FakeSidecarApi(
      devices: const [android14, android11],
      cameraRunError: const SidecarResponseException(failure),
    );
    await pumpApp(tester, api);
    await scrollAndTap(tester, find.text(android14.name));
    await chooseCamera(tester);
    for (final option in ['Front', '1440p', '180°', 'On']) {
      await scrollAndTap(tester, find.text(option));
    }
    await scrollAndTap(tester, find.text('Open camera'));
    await scrollAndTap(tester, find.text('Retry'));

    expect(api.cameraRuns, hasLength(2));
    expect(
      api.cameraRuns.last.settings,
      const CameraSettings(
        facing: CameraFacing.front,
        quality: CameraQuality.qhd,
        rotation: CameraRotation.halfTurn,
        microphone: true,
      ),
    );

    // The card with the reason fits too.
    await scrollAndTap(tester, find.text(android11.name));
    expect(find.text(tooOld), findsNWidgets(2));
  });
}
