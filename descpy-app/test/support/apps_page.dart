import 'package:descpy_app/core/domain/device.dart';
import 'package:descpy_app/core/ui/letter_tile.dart';
import 'package:descpy_app/features/apps/domain/device_app.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_test/flutter_test.dart';

import 'fake_app_sidecar.dart';
import 'fake_sidecar_api.dart';
import 'pump_app.dart';

DeviceApp user(String name, String package) =>
    DeviceApp(name: name, package: package, kind: AppKind.user);
DeviceApp system(String name, String package) =>
    DeviceApp(name: name, package: package, kind: AppKind.system);

final chrome = system('Chrome', 'com.android.chrome');
final gmail = user('Gmail', 'com.google.android.gm');
final zalo = user('Zalo', 'com.zing.zalo');

FakeSidecarApi apiWith({
  List<DeviceApp>? apps,
  List<Device> devices = const [pixel],
}) => FakeSidecarApi(
  devices: devices,
  apps: {
    pixel.serial: apps ?? [chrome, gmail, zalo],
    galaxy.serial: [user('Notes', 'com.samsung.notes')],
  },
);

Finder tileOf(String name) => find.ancestor(
  of: find.text(name, skipOffstage: false),
  matching: find.byType(LetterTile, skipOffstage: false),
);

/// Shows the apps in a window that has room for the whole page.
Future<void> openApps(
  WidgetTester tester,
  FakeSidecarApi api, {
  FakeSidecar? sidecar,
}) async {
  tester.view
    ..physicalSize = const Size(1000, 1600)
    ..devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  await pumpApp(tester, api, sidecar: sidecar);
  await scrollAndTap(tester, find.text('Apps'));
}

void expectAnnounced(WidgetTester tester, String text) => expect(
  tester.getSemantics(find.text(text)),
  isSemantics(label: text, isLiveRegion: true),
);

/// Scrolls from the top through the whole page, so that all of it is laid
/// out: an overflow fails the test.
Future<void> scrollTo(WidgetTester tester, Finder finder) async {
  final position = tester
      .state<ScrollableState>(find.byType(Scrollable).first)
      .position;
  position.jumpTo(0);
  await tester.pump();
  await tester.scrollUntilVisible(
    finder,
    200,
    scrollable: find.byType(Scrollable).first,
  );
  await tester.ensureVisible(finder);
  await tester.pump();
}
