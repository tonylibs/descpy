import 'dart:async';
import 'dart:convert';

import 'package:descpy_app/app.dart';
import 'package:descpy_app/core/application/device_monitor.dart';
import 'package:descpy_app/core/domain/device.dart';
import 'package:descpy_app/core/domain/health_report.dart';
import 'package:descpy_app/core/domain/sidecar_exception.dart';
import 'package:descpy_app/core/domain/sidecar_state.dart';
import 'package:descpy_app/core/presentation/bloc/health_bloc.dart';
import 'package:descpy_app/core/ui/letter_tile.dart';
import 'package:descpy_app/features/apps/domain/device_app.dart';
import 'package:descpy_app/features/apps/presentation/app_grid.dart';
import 'package:flutter/gestures.dart';
import 'package:flutter/semantics.dart';
import 'package:flutter/services.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart' show Icons;
import 'package:remix/remix.dart' show RemixSpinner;

import '../../../support/app_icon_png.dart';
import '../../../support/fake_app_sidecar.dart';
import '../../../support/fake_sidecar_api.dart';
import '../../../support/pump_app.dart';

const longName = 'An app with a name that is far too long for its tile';
const failure = SidecarResponseException('scrcpy --list-apps failed');
const loadFailed = "Couldn't load the apps.";

DeviceApp user(String name, String package) =>
    DeviceApp(name: name, package: package, kind: AppKind.user);
DeviceApp system(String name, String package) =>
    DeviceApp(name: name, package: package, kind: AppKind.system);

final chrome = system('Chrome', 'com.android.chrome');
final gmail = user('Gmail', 'com.google.android.gm');
final zalo = user('Zalo', 'com.zing.zalo');
const music = DeviceApp(
  name: 'com.example.music',
  package: 'com.example.music',
  kind: AppKind.user,
  isAsleep: true,
);
const sleepNote =
    'Apps with a moon are asleep on the phone, and only their package is '
    'known. Opening one wakes it. Refresh then shows its name.';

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

/// One frame and a bit, because a spinner would never let it settle.
Future<void> pumpShortly(WidgetTester tester) async {
  await tester.pump();
  await tester.pump(const Duration(milliseconds: 50));
}

/// Also runs what the last frame started, as icons are requested after a frame.
Future<void> settleIcons(WidgetTester tester) async {
  await tester.pumpAndSettle();
  await tester.pump(Duration.zero);
  await tester.pumpAndSettle();
}

bool isRefreshAppsEnabled(WidgetTester tester) => tester
    .getSemantics(
      find.descendant(
        of: find.byTooltip('Refresh apps'),
        matching: find.byType(Icon),
      ),
    )
    .getSemanticsData()
    .hasAction(SemanticsAction.tap);

void expectAnnounced(WidgetTester tester, String text) => expect(
  tester.getSemantics(find.text(text)),
  isSemantics(label: text, isLiveRegion: true),
);

void main() {
  group('launcher icons', () {
    testWidgets('shows an icon without blocking the list or asleep indicator', (
      tester,
    ) async {
      final api = apiWith(apps: [gmail, zalo, music]);
      final gate = api.appIconsGate = Completer<void>();
      final png = base64Decode(appIconPng);
      api.appIcons[pixel.serial] = {gmail.package: png};

      await openApps(tester, api);
      await settleIcons(tester);
      final gmailTile = tileOf(gmail.name);
      expect(gmailTile, findsOneWidget);
      expect(tester.widget<LetterTile>(gmailTile).iconBytes, isNull);
      expect(tester.widget<LetterTile>(tileOf(music.name)).isAsleep, isTrue);
      expect(api.appIconCalls, hasLength(1));
      expect(api.appIconCalls.single.serial, pixel.serial);
      expect(
        api.appIconCalls.single.packages,
        unorderedEquals([gmail.package, zalo.package]),
      );

      gate.complete();
      await settleIcons(tester);
      expect(tester.widget<LetterTile>(gmailTile).iconBytes, same(png));
      expect(
        find.descendant(of: gmailTile, matching: find.byType(Image)),
        findsOneWidget,
      );
      expect(tester.widget<LetterTile>(tileOf(zalo.name)).iconBytes, isNull);
      expect(api.appIconCalls, hasLength(1));

      api.appIcons[pixel.serial] = {};
      await tester.tap(find.byTooltip('Refresh apps'));
      await settleIcons(tester);
      expect(api.appIconCalls, hasLength(2));
      expect(tester.widget<LetterTile>(gmailTile).iconBytes, isNull);
    });

    testWidgets(
      'ignores an old result for the same package on another device',
      (tester) async {
        final api = apiWith();
        api.apps = {
          pixel.serial: [gmail],
          galaxy.serial: [gmail],
        };
        api.appIcons[pixel.serial] = {gmail.package: base64Decode(appIconPng)};
        final old = api.appIconsGate = Completer<void>();

        await openApps(tester, api);
        await settleIcons(tester);
        expect(api.appIconCalls.single.serial, pixel.serial);
        api.appIconsGate = null;
        api.watch.push([galaxy]);
        await settleIcons(tester);
        expect(api.appIconCalls.last.serial, galaxy.serial);
        old.complete();
        await settleIcons(tester);
        expect(tester.widget<LetterTile>(tileOf(gmail.name)).iconBytes, isNull);
      },
    );
  });

  group('showing apps', () {
    testWidgets('lists the user apps of the only ready device', (tester) async {
      await openApps(tester, apiWith());

      expect(find.text('Apps · Pixel 8'), findsOneWidget);
      expect(find.text('User apps (2)'), findsOneWidget);
      expect(find.text('Gmail'), findsOneWidget);
      expect(find.text('Zalo'), findsOneWidget);
      expect(find.text('Chrome'), findsNothing);
      expect(find.text('Run'), findsNothing);
      expectAnnounced(tester, 'User apps (2)');
    });

    testWidgets('asks to select one of several devices, then follows it', (
      tester,
    ) async {
      final api = apiWith(devices: const [pixel, galaxy]);
      await openApps(tester, api);
      expect(find.text('Select a device to see its apps.'), findsOneWidget);
      expect(find.byType(LetterTile), findsNothing);
      expect(isRefreshAppsEnabled(tester), isFalse);

      await scrollAndTap(tester, find.text('Pixel 8'));
      expect(find.text('Apps · Pixel 8'), findsOneWidget);
      expect(find.text('Gmail'), findsOneWidget);

      await scrollAndTap(tester, find.text('Galaxy S23'));
      expect(find.text('Apps · Galaxy S23'), findsOneWidget);
      expect(find.text('Gmail'), findsNothing);
      await scrollAndTap(tester, find.text('Notes'));
      expect(api.appRuns, [
        (serial: galaxy.serial, package: 'com.samsung.notes'),
      ]);
    });

    testWidgets('says that a ready device is needed', (tester) async {
      await openApps(tester, apiWith(devices: const []));
      expect(find.text('A ready device is needed.'), findsOneWidget);
    });

    testWidgets('builds only the visible ones of 500 apps', (tester) async {
      await openApps(
        tester,
        apiWith(apps: [for (var i = 0; i < 500; i++) user('App $i', 'a.b$i')]),
      );
      expect(find.text('User apps (500)'), findsOneWidget);
      final built = find
          .byType(LetterTile, skipOffstage: false)
          .evaluate()
          .length;
      expect(built, inInclusiveRange(12, 150));

      await tester.scrollUntilVisible(
        find.text('App 499'),
        1000,
        scrollable: find.byType(Scrollable).first,
      );
      expect(find.text('App 0', skipOffstage: false), findsNothing);
    });
  });

  group('sleeping apps', () {
    testWidgets('are marked, explained and can be opened', (tester) async {
      final api = apiWith(apps: [gmail, music]);
      await openApps(tester, api);
      expect(find.text('User apps (2)'), findsOneWidget);
      expect(find.text(sleepNote), findsOneWidget);
      final moon = find.byIcon(Icons.bedtime);
      expect(moon, findsOneWidget);
      expect(
        find.descendant(of: tileOf(music.name), matching: moon),
        findsOneWidget,
      );

      await tester.tap(tileOf(music.name));
      await tester.pumpAndSettle();
      expect(api.appRuns.single.package, music.package);

      api.apps[pixel.serial] = [gmail, user('Music', music.package)];
      await tester.tap(find.byTooltip('Refresh apps'));
      await tester.pumpAndSettle();
      expect(find.text('Music'), findsOneWidget);
      expect(moon, findsNothing);
      expect(find.text(sleepNote), findsNothing);
    });

    testWidgets('are not explained when none is shown', (tester) async {
      await openApps(tester, apiWith(apps: [chrome, music]));
      await scrollAndTap(tester, find.text('System'));
      expect(find.text(sleepNote), findsNothing);
    });
  });

  group('filter and search', () {
    testWidgets('counts the apps of each filter, and keeps it', (tester) async {
      final api = apiWith(
        apps: [
          for (var i = 0; i < 62; i++) user('U$i', 'user.a$i'),
          for (var i = 0; i < 22; i++) system('S$i', 'system.a$i'),
        ],
      );
      await openApps(tester, api);
      expect(find.text('User apps (62)'), findsOneWidget);

      await scrollAndTap(tester, find.text('System'));
      expect(find.text('System apps (22)'), findsOneWidget);
      expect(find.text('S0'), findsOneWidget);
      expect(find.text('U0'), findsNothing);

      await scrollAndTap(tester, find.text('Mirror'));
      await scrollAndTap(tester, find.text('Apps'));
      expect(find.text('System apps (22)'), findsOneWidget);
    });

    testWidgets('finds apps by package', (tester) async {
      await openApps(tester, apiWith());
      await scrollAndTap(tester, find.text('All'));
      await tester.enterText(find.byType(EditableText), ' Android.CHR');
      await tester.pumpAndSettle();
      expect(find.text('All apps (1)'), findsOneWidget);
      expect(find.text('Chrome'), findsOneWidget);
      expect(find.text('Zalo'), findsNothing);

      await tester.enterText(find.byType(EditableText), 'nothing');
      await tester.pumpAndSettle();
      expectAnnounced(tester, 'No apps match');

      await tester.enterText(find.byType(EditableText), '');
      await tester.pumpAndSettle();
      expect(find.text('All apps (3)'), findsOneWidget);
    });

    testWidgets('says when the phone has no such apps', (tester) async {
      await openApps(tester, apiWith(apps: [chrome]));
      expect(find.text('Pixel 8 has no user apps.'), findsOneWidget);
      expect(find.text('No apps match'), findsNothing);
    });
  });

  group('loading', () {
    testWidgets('shows placeholders on the first visit only', (tester) async {
      final api = apiWith()..appsGate = Completer();
      await openApps(tester, api);
      expect(find.byType(PlaceholderGrid), findsOneWidget);
      expect(isRefreshAppsEnabled(tester), isFalse);
      expectAnnounced(tester, 'Loading apps…');

      api.appsGate!.complete();
      await tester.pumpAndSettle();
      expect(find.byType(PlaceholderGrid), findsNothing);
      expect(find.text('Gmail'), findsOneWidget);
      expect(find.text('Loading apps…'), findsNothing);
      expect(isRefreshAppsEnabled(tester), isTrue);

      await scrollAndTap(tester, find.text('Mirror'));
      api
        ..appsGate = Completer()
        ..apps = {
          pixel.serial: [zalo],
        };
      await scrollAndTap(tester, find.text('Apps'));
      expect(find.byType(PlaceholderGrid), findsNothing);
      await scrollAndTap(tester, find.text('Gmail'));
      expect(api.appRuns.single.package, gmail.package);

      api.appsGate!.complete();
      await tester.pumpAndSettle();
      expect(find.text('Gmail'), findsNothing);
      expect(find.text('User apps (1)'), findsOneWidget);
    });

    testWidgets('refreshes', (tester) async {
      final api = apiWith(apps: [zalo]);
      await openApps(tester, api);
      api.apps = {
        pixel.serial: [gmail, zalo],
      };
      await scrollAndTap(tester, find.byTooltip('Refresh apps'));
      expect(find.text('Gmail'), findsOneWidget);
      expect(api.appsCalls, hasLength(2));
    });

    testWidgets('explains a failed first load and retries', (tester) async {
      final api = apiWith()..appsError = failure;
      await openApps(tester, api);
      expectAnnounced(tester, loadFailed);
      expect(find.byType(PlaceholderGrid), findsNothing);
      expect(find.textContaining('scrcpy'), findsNothing);
      expect(api.healthCalls, 2);

      api.appsError = null;
      await scrollAndTap(tester, find.text('Retry'));
      expect(find.text(loadFailed), findsNothing);
      expect(find.text('Gmail'), findsOneWidget);
    });

    testWidgets('keeps the apps usable when a refresh fails', (tester) async {
      final api = apiWith();
      await openApps(tester, api);
      api.appsError = failure;
      await scrollAndTap(tester, find.byTooltip('Refresh apps'));
      expect(find.text(loadFailed), findsOneWidget);
      expect(
        tester.getTopLeft(find.text(loadFailed)).dy,
        lessThan(tester.getTopLeft(find.text('Gmail')).dy),
      );
      await scrollAndTap(tester, find.text('Gmail'));
      expect(api.appRuns, hasLength(1));
    });
  });

  group('opening', () {
    testWidgets('opens two apps, each with its own spinner', (tester) async {
      final api = apiWith();
      await openApps(tester, api);

      await tester.tap(find.text('Gmail'));
      await pumpShortly(tester);
      await tester.tap(find.text('Gmail'));
      await tester.tap(find.text('Zalo'));
      await pumpShortly(tester);

      expect(find.byType(RemixSpinner), findsNWidgets(2));
      expectAnnounced(tester, 'Opening Gmail, Zalo…');
      expect(api.appRuns, [
        (serial: pixel.serial, package: gmail.package),
        (serial: pixel.serial, package: zalo.package),
      ]);

      await tester.pump(const Duration(seconds: 3));
      await tester.pumpAndSettle();
      expect(find.byType(RemixSpinner), findsNothing);
      await scrollAndTap(tester, find.text('Gmail'));
      expect(api.appRuns, hasLength(3));
    });

    testWidgets('retries the app that failed', (tester) async {
      final api = apiWith()..appRunError = failure;
      await openApps(tester, api);
      await scrollAndTap(tester, find.text('Zalo'));
      expectAnnounced(tester, "Couldn't open Zalo.");
      expect(find.byType(RemixSpinner), findsNothing);
      expect(find.textContaining('scrcpy'), findsNothing);

      api.appRunError = null;
      await scrollAndTap(tester, find.text('Retry'));
      expect(find.text("Couldn't open Zalo."), findsNothing);
      expect(api.appRuns, [
        (serial: pixel.serial, package: zalo.package),
        (serial: pixel.serial, package: zalo.package),
      ]);
    });

    testWidgets('works with the keyboard and a slow click', (tester) async {
      final api = apiWith();
      await openApps(tester, api);
      await tabTo(tester, 'Zalo');
      await tester.sendKeyEvent(LogicalKeyboardKey.enter);
      await tester.pumpAndSettle();
      expect(api.appRuns.single.package, zalo.package);

      final pointer = await tester.startGesture(
        tester.getCenter(find.text('Gmail')),
        kind: PointerDeviceKind.mouse,
      );
      await tester.pump();
      await tester.pump(const Duration(seconds: 2));
      await pointer.up();
      await tester.pumpAndSettle();
      expect(api.appRuns.last.package, gmail.package);
      expect(api.appRuns, hasLength(2));
    });

    testWidgets('forgets spinners when another device is selected', (
      tester,
    ) async {
      final api = apiWith(devices: const [pixel, galaxy]);
      await openApps(tester, api);
      await scrollAndTap(tester, find.text('Pixel 8'));
      final gate = api.appRunGates[gmail.package] = Completer();
      api.appRunError = failure;
      await tester.tap(find.text('Gmail'));
      await pumpShortly(tester);
      expect(find.byType(RemixSpinner), findsOneWidget);

      await tester.tap(find.text('Galaxy S23'));
      await tester.pumpAndSettle();
      gate.complete();
      await tester.pump(const Duration(seconds: 4));
      expect(find.byType(RemixSpinner), findsNothing);
      expect(find.textContaining("Couldn't open"), findsNothing);
    });
  });

  group('when apps cannot be opened', () {
    testWidgets('disables the tiles until the phone is back', (tester) async {
      final api = apiWith();
      await openApps(tester, api);

      api.watch.push(const []);
      await tester.pumpAndSettle();
      expectAnnounced(tester, "Pixel 8 isn't connected.");
      expect(isButtonEnabled(tester, 'Gmail'), isFalse);
      expect(isRefreshAppsEnabled(tester), isFalse);
      await tester.tap(find.text('Gmail'));
      await tester.pumpAndSettle();
      expect(api.appRuns, isEmpty);

      // Search and filter still work.
      await scrollAndTap(tester, find.text('All'));
      await tester.enterText(find.byType(EditableText), 'chrome');
      await tester.pumpAndSettle();
      expect(find.text('All apps (1)'), findsOneWidget);

      api.appsGate = Completer();
      api.watch.push(const [pixel]);
      await tester.pumpAndSettle();
      expect(find.text("Pixel 8 isn't connected."), findsNothing);
      expect(isButtonEnabled(tester, 'Chrome'), isTrue);
      expect(api.appsCalls, hasLength(2));
      api.appsGate!.complete();
      await tester.pumpAndSettle();
    });

    testWidgets('disables the tiles while descpy is unhealthy', (tester) async {
      final api = apiWith();
      await openApps(tester, api);
      api.health = const Unhealthy(reason: 'Broken.', hint: 'Repair it.');
      tester
          .element(find.byType(AppGrid))
          .read<HealthBloc>()
          .add(const HealthCheckRequested());
      await tester.pumpAndSettle();
      expect(find.text('descpy has to be ready first.'), findsOneWidget);
      expect(isButtonEnabled(tester, 'Gmail'), isFalse);
      expect(isRefreshAppsEnabled(tester), isFalse);
    });

    testWidgets('forgets the device once the service is down', (tester) async {
      final api = apiWith();
      await openApps(tester, api);
      api
        ..healthError = const SidecarUnreachableException()
        ..devices = const [];
      tester
          .element(find.byType(AppGrid))
          .read<HealthBloc>()
          .add(const HealthCheckRequested());
      await tester.pumpAndSettle();
      expect(find.byType(AppGrid), findsNothing);

      api.healthError = null;
      await tester.tap(find.text('Retry'));
      await tester.pumpAndSettle();
      expect(find.text('A ready device is needed.'), findsOneWidget);
      expect(find.byType(AppGrid), findsNothing);
    });

    testWidgets('keeps the grid while the app restarts its sidecar', (
      tester,
    ) async {
      final api = apiWith();
      final sidecar = FakeSidecar(const SidecarRunning());
      await openApps(tester, api, sidecar: sidecar);

      api.devicesError = const SidecarUnreachableException();
      api.watch.end();
      sidecar.become(const SidecarRestarting());
      await tester.pumpAndSettle();
      expect(find.text('Apps · Pixel 8'), findsOneWidget);
      expect(isButtonEnabled(tester, 'Gmail'), isFalse);
      expect(api.appsCalls, hasLength(1));

      api.devicesError = null;
      sidecar.become(const SidecarRunning());
      await tester.pump(deviceReconnectDelay);
      await tester.pumpAndSettle();
      expect(isButtonEnabled(tester, 'Gmail'), isTrue);
      expect(api.appsCalls, hasLength(2));
    });
  });

  group('in a narrow window with 2x text', () {
    Future<void> openNarrow(WidgetTester tester, FakeSidecarApi api) async {
      useNarrowWindowWithLargeText(tester);
      await pumpApp(tester, api);
      await scrollAndTap(tester, find.text('Apps'));
    }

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

    testWidgets('everything can be used', (tester) async {
      final api = apiWith(
        apps: [
          user(longName, 'a.long'),
          user('Zalo', 'com.zing.zalo'),
          chrome,
          music,
        ],
      );
      await openNarrow(tester, api);

      await scrollTo(tester, find.text(sleepNote));
      await scrollTo(tester, find.text(longName));
      await tester.tap(find.text(longName));
      await tester.pumpAndSettle();
      await scrollTo(tester, find.text('Zalo'));
      await tester.tap(find.text('Zalo'));
      await tester.pumpAndSettle();
      expect(api.appRuns.map((run) => run.package), [
        'a.long',
        'com.zing.zalo',
      ]);

      await scrollTo(tester, find.byTooltip('Refresh apps'));
      await tester.tap(find.byTooltip('Refresh apps'));
      await tester.pumpAndSettle();
      expect(api.appsCalls, hasLength(2));

      await scrollTo(tester, find.text('System'));
      await tester.tap(find.text('System'));
      await tester.enterText(find.byType(EditableText), 'chr');
      await tester.pumpAndSettle();
      await scrollTo(tester, find.text('Chrome'));
      expect(find.text('Chrome'), findsOneWidget);
    });

    testWidgets('each other state fits', (tester) async {
      final api = apiWith(apps: [user(longName, 'a.long')])
        ..appsGate = Completer();
      await openNarrow(tester, api);
      await scrollTo(tester, find.byType(PlaceholderGrid));

      api.appsError = failure;
      api.appsGate!.complete();
      await tester.pumpAndSettle();
      await scrollTo(tester, find.text('Retry'));
      api
        ..appsError = null
        ..appRunError = failure;
      await tester.tap(find.text('Retry'));
      await tester.pumpAndSettle();

      await scrollTo(tester, find.text(longName));
      await tester.tap(find.text(longName));
      await tester.pumpAndSettle();
      await scrollTo(tester, find.text("Couldn't open $longName."));

      api.watch.push(const []);
      await tester.pumpAndSettle();
      await scrollTo(tester, find.text("Pixel 8 isn't connected."));

      await tester.enterText(find.byType(EditableText), 'nothing');
      await tester.pumpAndSettle();
      await scrollTo(tester, find.text('No apps match'));
    });

    testWidgets('the missing device fits', (tester) async {
      await openNarrow(tester, apiWith(devices: const []));
      await scrollTo(tester, find.text('A ready device is needed.'));
    });
  });

  group('mode cards', () {
    for (final (count, width, columns) in [
      (3, 720.0, 3),
      (3, 676.0, 3),
      (3, 675.0, 1),
      (3, 448.0, 1),
      (3, 200.0, 1),
      (4, 904.0, 4),
      (4, 903.0, 2),
      (4, 448.0, 2),
      (4, 447.0, 1),
      (2, 448.0, 2),
    ]) {
      test('$count cards in a width of $width have $columns columns', () {
        expect(
          cardColumns(
            count: count,
            width: width,
            minCardWidth: 220,
            spacing: 8,
          ),
          columns,
        );
      });
    }

    testWidgets('are in two rows of two when there is room', (tester) async {
      await pumpApp(tester, apiWith());
      final tops = {
        for (final text in ['Mirror', 'Dex', 'Camera', 'Apps'])
          tester.getTopLeft(find.text(text)).dy,
      };
      expect(tops, hasLength(2));
    });
  });
}
