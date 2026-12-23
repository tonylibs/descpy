import 'dart:async';

import 'package:descpy_app/core/domain/device.dart';
import 'package:descpy_app/core/domain/health_report.dart';
import 'package:descpy_app/core/domain/sidecar_exception.dart';
import 'package:descpy_app/core/presentation/bloc/devices_bloc.dart';
import 'package:descpy_app/di/dependencies.dart';
import 'package:descpy_app/features/apps/apps_providers.dart';
import 'package:descpy_app/features/apps/domain/device_app.dart';
import 'package:fake_async/fake_async.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../support/fake_repositories.dart';
import '../../support/fake_sidecar_api.dart';

const chrome = DeviceApp(
  name: 'Chrome',
  package: 'com.android.chrome',
  kind: AppKind.system,
);
const gmail = DeviceApp(
  name: 'Gmail',
  package: 'com.google.android.gm',
  kind: AppKind.system,
);
const zalo = DeviceApp(
  name: 'Zalo',
  package: 'com.zing.zalo',
  kind: AppKind.user,
);
const failure = SidecarResponseException('scrcpy failed');

void main() {
  /// Runs [body] with everything the Apps screen watches being watched.
  void withApps(
    FakeSidecarApi api,
    void Function(ProviderContainer container, FakeAsync async) body,
  ) {
    fakeAsync((async) {
      final container = ProviderContainer(
        retry: (_, _) => null,
        overrides: [...repositoriesFrom(api)],
      );
      final devices = DevicesBloc(
        health: container.read(healthMonitorProvider),
        devices: container.read(deviceMonitorProvider),
      )..add(const DevicesStarted());
      container
        ..listen(shownAppsProvider, (_, _) {})
        ..listen(appLaunchProvider, (_, _) {});
      async.elapse(const Duration(milliseconds: 10));
      body(container, async);
      unawaited(devices.close());
      container.dispose();
      async.elapse(const Duration(minutes: 1));
    });
  }

  void settle(FakeAsync async) =>
      async.elapse(const Duration(milliseconds: 10));

  FakeSidecarApi apiWith({List<Device> devices = const [pixel]}) =>
      FakeSidecarApi(
        devices: devices,
        apps: {
          pixel.serial: const [chrome, zalo],
          galaxy.serial: const [gmail],
        },
      );

  group('the list', () {
    test('is loaded for the target device', () {
      withApps(apiWith(), (container, _) {
        expect(container.read(shownDeviceProvider), pixel);
        expect(container.read(shownAppsProvider).apps, const [chrome, zalo]);
        expect(container.read(appsBlockedReasonProvider), isNull);
      });
    });

    test('stays during a reload and after a failed one', () {
      final api = apiWith();
      withApps(api, (container, async) {
        api
          ..appsGate = Completer()
          ..appsError = failure;
        container.invalidate(deviceAppsProvider(pixel.serial));
        settle(async);
        var shown = container.read(shownAppsProvider);
        expect(shown.isLoading, isTrue);
        expect(shown.apps, const [chrome, zalo]);

        api.appsGate!.complete();
        settle(async);
        shown = container.read(shownAppsProvider);
        expect(shown.isLoading, isFalse);
        expect(shown.hasFailed, isTrue);
        expect(shown.apps, const [chrome, zalo]);
        expect(api.healthCalls, 2);
        // The health check must not start the list over.
        expect(api.appsCalls, hasLength(2));
      });
    });

    test('is loaded again when the device is back', () {
      final api = apiWith();
      withApps(api, (container, async) {
        api.watch.push(const []);
        settle(async);
        expect(container.read(shownDeviceProvider), pixel);
        expect(container.read(shownAppsProvider).apps, const [chrome, zalo]);
        expect(
          container.read(appsBlockedReasonProvider),
          "Pixel 8 isn't connected.",
        );
        expect(api.appsCalls, hasLength(1));

        api.apps = {
          pixel.serial: const [chrome],
        };
        api.watch.push(const [pixel]);
        settle(async);
        expect(container.read(appsBlockedReasonProvider), isNull);
        expect(api.appsCalls, hasLength(2));
        expect(container.read(shownAppsProvider).apps, const [chrome]);
      });
    });

    test('is not requested while the device or descpy is not ready', () {
      final api = FakeSidecarApi(
        health: const Unhealthy(reason: 'Broken.', hint: 'Repair it.'),
      );
      withApps(api, (container, async) {
        expect(
          container.read(appsBlockedReasonProvider),
          'descpy has to be ready first.',
        );
        expect(container.read(shownDeviceProvider), isNull);
        expect(api.appsCalls, isEmpty);

        api
          ..health = const Healthy()
          ..devices = const [
            Device(
              name: 'Pixel 8',
              serial: '1A2B3C4D',
              state: DeviceState.unauthorized,
            ),
          ];
        container.read(healthMonitorProvider).check();
        settle(async);
        expect(
          container.read(appsBlockedReasonProvider),
          'A ready device is needed.',
        );
        expect(api.appsCalls, isEmpty);
      });
    });

    test('stays when descpy becomes unhealthy', () {
      final api = apiWith();
      withApps(api, (container, async) {
        api.health = const Unhealthy(reason: 'Broken.', hint: 'Repair it.');
        container.read(healthMonitorProvider).check();
        settle(async);
        expect(container.read(shownDeviceProvider), pixel);
        expect(container.read(shownAppsProvider).apps, const [chrome, zalo]);
        expect(
          container.read(appsBlockedReasonProvider),
          'descpy has to be ready first.',
        );
      });
    });

    test('asks to select one of several devices', () {
      final api = apiWith(devices: const [pixel, galaxy]);
      withApps(api, (container, async) {
        expect(container.read(shownDeviceProvider), isNull);
        expect(
          container.read(appsBlockedReasonProvider),
          'Select a device to see its apps.',
        );
        expect(api.appsCalls, isEmpty);

        container.read(deviceMonitorProvider).select(galaxy);
        settle(async);
        expect(container.read(shownDeviceProvider), galaxy);
        expect(container.read(shownAppsProvider).apps, const [gmail]);
      });
    });
  });

  group('matchingApps', () {
    const apps = [chrome, gmail, zalo];

    for (final (filter, search, expected) in [
      (AppFilter.user, '', [zalo]),
      (AppFilter.system, '', [chrome, gmail]),
      (AppFilter.all, '', apps),
      (AppFilter.all, 'android.CHR', [chrome]),
      (AppFilter.all, '  gMa ', [gmail]),
      (AppFilter.all, '   ', apps),
      (AppFilter.all, 'com.', apps),
      (AppFilter.user, 'chrome', <DeviceApp>[]),
    ]) {
      test('finds ${expected.length} for "$search" in ${filter.name}', () {
        expect(matchingApps(apps, filter: filter, search: search), expected);
      });
    }
  });

  group('opening', () {
    AppLaunches launches(ProviderContainer container) =>
        container.read(appLaunchProvider);

    void open(ProviderContainer container, DeviceApp app) =>
        unawaited(container.read(appLaunchProvider.notifier).open(app));

    test('takes at least three seconds, and ignores more clicks', () {
      final api = apiWith();
      withApps(api, (container, async) {
        open(container, chrome);
        open(container, chrome);
        async.elapse(const Duration(milliseconds: 2900));
        open(container, chrome);
        expect(launches(container).opening, {chrome});
        expect(api.appRuns, [(serial: pixel.serial, package: chrome.package)]);

        async.elapse(const Duration(milliseconds: 200));
        expect(launches(container).opening, isEmpty);
        expect(launches(container).failed, isNull);

        open(container, chrome);
        settle(async);
        expect(api.appRuns, hasLength(2));
      });
    });

    test('takes as long as the request', () {
      final api = apiWith();
      withApps(api, (container, async) {
        final gate = api.appRunGates[chrome.package] = Completer();
        open(container, chrome);
        async.elapse(const Duration(seconds: 12));
        expect(launches(container).opening, {chrome});
        gate.complete();
        settle(async);
        expect(launches(container).opening, isEmpty);
      });
    });

    test('works for two apps at once', () {
      final api = apiWith();
      withApps(api, (container, async) {
        open(container, chrome);
        async.elapse(const Duration(seconds: 1));
        open(container, zalo);
        expect(launches(container).opening, {chrome, zalo});
        async.elapse(const Duration(milliseconds: 2100));
        expect(launches(container).opening, {zalo});
        async.elapse(const Duration(seconds: 1));
        expect(launches(container).opening, isEmpty);
        expect(api.appRuns.map((run) => run.package), [
          chrome.package,
          zalo.package,
        ]);
      });
    });

    test('keeps the app that failed, and checks health', () {
      final api = apiWith()..appRunError = failure;
      withApps(api, (container, async) {
        open(container, chrome);
        settle(async);
        expect(api.healthCalls, 2);
        async.elapse(const Duration(seconds: 3));
        expect(launches(container).opening, isEmpty);
        expect(launches(container).failed, chrome);

        api.appRunError = null;
        open(container, chrome);
        expect(launches(container).failed, isNull);
        async.elapse(const Duration(seconds: 4));
        expect(launches(container).failed, isNull);
      });
    });

    test('is forgotten when the device changes, also when it ends later', () {
      final api = apiWith(devices: const [pixel, galaxy]);
      withApps(api, (container, async) {
        container.read(deviceMonitorProvider).select(pixel);
        settle(async);
        final gate = api.appRunGates[chrome.package] = Completer();
        api.appRunError = failure;
        open(container, chrome);
        settle(async);
        expect(launches(container).opening, {chrome});

        container.read(deviceMonitorProvider).select(galaxy);
        settle(async);
        expect(launches(container).opening, isEmpty);

        gate.complete();
        async.elapse(const Duration(seconds: 5));
        expect(launches(container).opening, isEmpty);
        expect(launches(container).failed, isNull);
      });
    });

    test('is forgotten when the device is unplugged, and impossible then', () {
      final api = apiWith();
      withApps(api, (container, async) {
        open(container, chrome);
        settle(async);
        api.watch.push(const []);
        settle(async);
        expect(launches(container).opening, isEmpty);

        open(container, zalo);
        settle(async);
        expect(launches(container).opening, isEmpty);
        expect(api.appRuns, hasLength(1));
      });
    });
  });
}
