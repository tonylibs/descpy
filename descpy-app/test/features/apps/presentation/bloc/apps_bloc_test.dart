import 'dart:async';
import 'dart:typed_data';

import 'package:descpy_app/core/domain/device.dart';
import 'package:descpy_app/core/domain/health_report.dart';
import 'package:descpy_app/core/domain/sidecar_exception.dart';
import 'package:descpy_app/core/domain/sidecar_state.dart';
import 'package:descpy_app/core/presentation/load_status.dart';
import 'package:descpy_app/features/apps/domain/app_template.dart';
import 'package:descpy_app/features/apps/domain/device_app.dart';
import 'package:descpy_app/features/apps/presentation/apps_blocked_reason.dart';
import 'package:descpy_app/features/apps/presentation/bloc/apps_bloc.dart';
import 'package:fake_async/fake_async.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../../../support/fake_sidecar_api.dart';
import '../../../../support/monitors.dart';
import '../../../../support/reported_errors.dart';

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
const asleep = DeviceApp(
  name: 'com.example.music',
  package: 'com.example.music',
  kind: AppKind.user,
  isAsleep: true,
);
const failure = SidecarResponseException('scrcpy failed');
const unhealthy = Unhealthy(reason: 'Broken.', hint: 'Repair it.');

/// The open Apps screen without its widgets, in fake time.
class _Apps {
  _Apps(this.api, this.async) : monitors = Monitors(api) {
    bloc = AppsBloc(
      repository: api,
      health: monitors.health,
      devices: monitors.devices,
    )..add(const AppsOpened());
    settle();
  }

  final FakeSidecarApi api;
  final FakeAsync async;
  final Monitors monitors;
  late final AppsBloc bloc;

  AppsState get state => bloc.state;
  String? get blockedReason => appsBlockedReason(state);

  void settle() => async.elapse(const Duration(milliseconds: 10));

  void send(AppsEvent event) {
    bloc.add(event);
    async.flushMicrotasks();
  }

  void open(DeviceApp app, [AppTemplate template = AppTemplate.builtIn]) =>
      send(AppOpenRequested(app, template));

  void select(Device device) {
    monitors.devices.select(device);
    settle();
  }

  void push(List<Device> devices) {
    api.watch.push(devices);
    settle();
  }

  void becomeUnhealthy() {
    api.health = unhealthy;
    monitors.health.check();
    settle();
  }

  void close() {
    unawaited(bloc.close());
    unawaited(monitors.close());
    async.elapse(const Duration(minutes: 1));
  }
}

void main() {
  void withApps(FakeSidecarApi api, void Function(_Apps apps) body) =>
      fakeAsync((async) {
        final apps = _Apps(api, async);
        body(apps);
        apps.close();
      });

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
      withApps(apiWith(), (it) {
        expect(it.state.shownDevice, pixel);
        expect(it.state.apps, const [chrome, zalo]);
        expect(it.state.listStatus, LoadStatus.loaded);
        expect(it.blockedReason, isNull);
      });
    });

    test('stays during a reload and after a failed one', () {
      withApps(apiWith(), (it) {
        final gate = Completer<void>();
        it.api
          ..appsGate = gate
          ..appsError = failure;
        it.send(const AppsRefreshRequested());
        expect(it.state.listStatus, LoadStatus.loading);
        expect(it.state.apps, const [chrome, zalo]);

        gate.complete();
        it.settle();
        expect(it.state.listStatus, LoadStatus.failed);
        expect(it.state.apps, const [chrome, zalo]);
        expect(it.api.healthCalls, 2);
        // The health check must not start the list over.
        expect(it.api.appsCalls, hasLength(2));
      });
    });

    test('is loaded again when the device is back', () {
      withApps(apiWith(), (it) {
        it.push(const []);
        expect(it.state.shownDevice, pixel);
        expect(it.state.apps, const [chrome, zalo]);
        expect(it.blockedReason, "Pixel 8 isn't connected.");
        expect(it.api.appsCalls, hasLength(1));

        it.api.apps = {
          pixel.serial: const [chrome],
        };
        it.push(const [pixel]);
        expect(it.blockedReason, isNull);
        expect(it.api.appsCalls, hasLength(2));
        expect(it.state.apps, const [chrome]);
      });
    });

    test('is not requested while the device or descpy is not ready', () {
      withApps(FakeSidecarApi(health: unhealthy), (it) {
        expect(it.blockedReason, 'descpy has to be ready first.');
        expect(it.state.shownDevice, isNull);
        expect(it.api.appsCalls, isEmpty);

        it.api
          ..health = const Healthy()
          ..devices = const [
            Device(
              name: 'Pixel 8',
              serial: '1A2B3C4D',
              state: DeviceState.unauthorized,
            ),
          ];
        it.monitors.health.check();
        it.settle();
        expect(it.blockedReason, 'A ready device is needed.');
        expect(it.api.appsCalls, isEmpty);
      });
    });

    test('stays when descpy becomes unhealthy', () {
      withApps(apiWith(), (it) {
        it.becomeUnhealthy();
        expect(it.state.shownDevice, pixel);
        expect(it.state.apps, const [chrome, zalo]);
        expect(it.state.listStatus, LoadStatus.none);
        expect(it.blockedReason, 'descpy has to be ready first.');
      });
    });

    test('stays while the app restarts its sidecar', () {
      withApps(apiWith(), (it) {
        it.monitors.sidecar.become(const SidecarRestarting());
        it.settle();
        expect(it.state.shownDevice, pixel);
        expect(it.state.apps, const [chrome, zalo]);
        expect(it.state.canOpen, isFalse);
      });
    });

    test('asks to select one of several devices', () {
      withApps(apiWith(devices: const [pixel, galaxy]), (it) {
        expect(it.state.shownDevice, isNull);
        expect(it.blockedReason, 'Select a device to see its apps.');
        expect(it.api.appsCalls, isEmpty);

        it.select(galaxy);
        expect(it.state.shownDevice, galaxy);
        expect(it.state.apps, const [gmail]);
      });
    });

    test('is that of the newer refresh when it finishes first', () {
      withApps(apiWith(), (it) {
        final older = it.api.appsGate = Completer<void>();
        it.send(const AppsRefreshRequested());
        it.api
          ..appsGate = null
          ..apps = {
            pixel.serial: const [chrome],
          };
        it.send(const AppsRefreshRequested());
        it.settle();
        expect(it.state.apps, const [chrome]);

        it.api
          ..apps = {
            pixel.serial: const [zalo],
          }
          ..appsError = failure;
        older.complete();
        it.settle();
        expect(it.state.apps, const [chrome]);
        expect(it.state.listStatus, LoadStatus.loaded);
        expect(it.api.healthCalls, 1);
      });
    });

    test('is not taken over from a device that is no longer shown', () {
      withApps(apiWith(devices: const [pixel, galaxy]), (it) {
        final older = it.api.appsGate = Completer<void>();
        it.select(pixel);
        it.api.appsGate = null;
        it.select(galaxy);
        older.complete();
        it.settle();
        expect(it.state.apps, const [gmail]);
        expect(it.state.listStatus, LoadStatus.loaded);
      });
    });

    test('is dropped when Apps is closed while loading', () {
      withApps(apiWith(), (it) {
        final gate = it.api.appsGate = Completer<void>();
        it.api.appsError = failure;
        it.send(const AppsRefreshRequested());
        it.send(const AppsClosed());
        gate.complete();
        it.settle();
        expect(it.state.listStatus, LoadStatus.none);
        expect(it.state.shownDevice, isNull);
        expect(it.api.healthCalls, 1);
      });
    });

    test('is shown at once and loaded again on the next visit', () {
      withApps(apiWith(), (it) {
        it.send(const AppsClosed());
        it.settle();
        it.api.appsGate = Completer();
        it.send(const AppsOpened());
        expect(it.state.apps, const [chrome, zalo]);
        expect(it.state.listStatus, LoadStatus.loading);
        expect(it.api.appsCalls, hasLength(2));
      });
    });

    test('is not loaded while Apps is closed', () {
      withApps(apiWith(), (it) {
        it.send(const AppsClosed());
        it.push(const [galaxy]);
        expect(it.api.appsCalls, hasLength(1));
      });
    });

    test('reports an unexpected error without a health check', () {
      final errors = reportedErrors();
      final api = apiWith()..appsError = Exception('bug');
      withApps(api, (it) {
        expect(it.state.listStatus, LoadStatus.failed);
        expect(errors, [api.appsError]);
        expect(api.healthCalls, 1);
      });
    });
  });

  group('opening', () {
    test('takes at least three seconds, and ignores more clicks', () {
      withApps(apiWith(), (it) {
        it
          ..open(chrome)
          ..open(chrome);
        it.async.elapse(const Duration(milliseconds: 2900));
        it.open(chrome);
        expect(it.state.opening, {chrome});
        expect(it.api.appRuns, [
          (serial: pixel.serial, package: chrome.package, templateId: null),
        ]);

        it.async.elapse(const Duration(milliseconds: 200));
        expect(it.state.opening, isEmpty);
        expect(it.state.failed, isNull);

        it.open(chrome);
        expect(it.api.appRuns, hasLength(2));
      });
    });

    test('takes as long as the request', () {
      withApps(apiWith(), (it) {
        final gate = it.api.appRunGates[chrome.package] = Completer();
        it.open(chrome);
        it.async.elapse(const Duration(seconds: 12));
        expect(it.state.opening, {chrome});
        gate.complete();
        it.settle();
        expect(it.state.opening, isEmpty);
      });
    });

    test('works for two apps at once', () {
      withApps(apiWith(), (it) {
        it.open(chrome);
        it.async.elapse(const Duration(seconds: 1));
        it.open(zalo);
        expect(it.state.opening, {chrome, zalo});
        it.async.elapse(const Duration(milliseconds: 2100));
        expect(it.state.opening, {zalo});
        it.async.elapse(const Duration(seconds: 1));
        expect(it.state.opening, isEmpty);
        expect(it.api.appRuns.map((run) => run.package), [
          chrome.package,
          zalo.package,
        ]);
      });
    });

    test('keeps the app that failed, and checks health', () {
      withApps(apiWith()..appRunError = failure, (it) {
        it.open(chrome);
        it.settle();
        expect(it.api.healthCalls, 2);
        it.async.elapse(const Duration(seconds: 3));
        expect(it.state.opening, isEmpty);
        expect(it.state.failed, const AppLaunch(chrome, AppTemplate.builtIn));

        it.api.appRunError = null;
        it.open(chrome);
        expect(it.state.failed, isNull);
        it.async.elapse(const Duration(seconds: 4));
        expect(it.state.failed, isNull);
      });
    });

    test('uses the template, and keeps it with the app that failed', () {
      const video = AppTemplate(
        id: 3,
        name: 'Video',
        settings: TemplateSettings(),
      );
      withApps(apiWith()..appRunError = failure, (it) {
        it
          ..open(chrome, video)
          // Once is enough, whatever the template.
          ..open(chrome);
        expect(it.api.appRuns, [
          (serial: pixel.serial, package: chrome.package, templateId: 3),
        ]);
        it.async.elapse(const Duration(seconds: 4));
        expect(it.state.failed, const AppLaunch(chrome, video));
      });
    });

    test('is forgotten when the device changes, also when it ends later', () {
      withApps(apiWith(devices: const [pixel, galaxy]), (it) {
        it.select(pixel);
        final gate = it.api.appRunGates[chrome.package] = Completer();
        it.api.appRunError = failure;
        it.open(chrome);
        expect(it.state.opening, {chrome});

        it.select(galaxy);
        expect(it.state.opening, isEmpty);

        gate.complete();
        it.async.elapse(const Duration(seconds: 5));
        expect(it.state.opening, isEmpty);
        expect(it.state.failed, isNull);
        expect(it.api.healthCalls, 1);
      });
    });

    test('is forgotten when the device is unplugged, and impossible then', () {
      withApps(apiWith(), (it) {
        it
          ..open(chrome)
          ..push(const []);
        expect(it.state.opening, isEmpty);

        it.open(zalo);
        expect(it.state.opening, isEmpty);
        expect(it.api.appRuns, hasLength(1));
      });
    });

    test('is forgotten when Apps is closed, also when it is opened again', () {
      withApps(apiWith()..appRunError = failure, (it) {
        final gate = it.api.appRunGates[chrome.package] = Completer();
        it
          ..open(chrome)
          ..send(const AppsClosed())
          ..send(const AppsOpened());
        gate.complete();
        it.async.elapse(const Duration(seconds: 5));
        expect(it.state.opening, isEmpty);
        expect(it.state.failed, isNull);
        expect(it.api.healthCalls, 1);
      });
    });

    test('reports an unexpected error, and checks health', () {
      final errors = reportedErrors();
      final api = apiWith()..appRunError = Exception('bug');
      withApps(api, (it) {
        it.open(chrome);
        it.async.elapse(const Duration(seconds: 4));
        expect(it.state.failed?.app, chrome);
        expect(errors, [api.appRunError]);
        expect(api.healthCalls, 2);
      });
    });
  });

  group('launcher icons', () {
    final png = Uint8List.fromList([1, 2, 3]);

    FakeSidecarApi apiWithIcons({List<Device> devices = const [pixel]}) =>
        apiWith(devices: devices)
          ..appIcons[pixel.serial] = {chrome.package: png};

    void ask(_Apps it, DeviceApp app) {
      it.send(AppIconRequested(app));
      it.settle();
    }

    test('are requested in one batch for all tiles of a frame', () {
      withApps(apiWithIcons(), (it) {
        it.bloc
          ..add(const AppIconRequested(chrome))
          ..add(const AppIconRequested(gmail))
          ..add(const AppIconRequested(zalo));
        it.settle();
        expect(it.api.appIconCalls.single.packages, [
          chrome.package,
          gmail.package,
          zalo.package,
        ]);
      });
    });

    test('are requested once, and a missing one is no error', () {
      withApps(apiWithIcons(), (it) {
        it
          ..send(const AppIconRequested(chrome))
          ..send(const AppIconRequested(zalo));
        ask(it, chrome);
        expect(it.state.icons, {chrome.package: same(png)});
        expect(
          it.api.appIconCalls.expand((call) => call.packages),
          unorderedEquals([chrome.package, zalo.package]),
        );
        expect(it.api.healthCalls, 1);
      });
    });

    test('are not requested for a sleeping app', () {
      withApps(apiWithIcons(), (it) {
        ask(it, asleep);
        expect(it.api.appIconCalls, isEmpty);
      });
    });

    test('are requested again after a refresh with an equal list', () {
      withApps(apiWithIcons(), (it) {
        ask(it, chrome);
        final version = it.state.iconVersion;
        it.send(const AppsRefreshRequested());
        it.settle();
        expect(it.state.icons, isEmpty);
        // Tells the tiles to ask again.
        expect(it.state.iconVersion, isNot(version));
        ask(it, chrome);
        expect(it.api.appIconCalls, hasLength(2));
        expect(it.state.icons, hasLength(1));
      });
    });

    test('stay after a failed refresh', () {
      withApps(apiWithIcons(), (it) {
        ask(it, chrome);
        it.api.appsError = failure;
        it.send(const AppsRefreshRequested());
        it.settle();
        ask(it, chrome);
        expect(it.state.icons, hasLength(1));
        expect(it.api.appIconCalls, hasLength(1));
      });
    });

    for (final (reason, change) in <(String, void Function(_Apps))>[
      ('Apps is closed', (it) => it.send(const AppsClosed())),
      ('descpy is no longer ready', (it) => it.becomeUnhealthy()),
      ('the device changes', (it) => it.select(galaxy)),
    ]) {
      test('are dropped when $reason, also those that come later', () {
        withApps(apiWithIcons(devices: const [pixel, galaxy]), (it) {
          it.select(pixel);
          ask(it, chrome);
          final gate = it.api.appIconsGate = Completer<void>();
          it.api.appIcons[pixel.serial] = {zalo.package: png};
          ask(it, zalo);
          expect(it.state.icons, hasLength(1));

          change(it);
          expect(it.state.icons, isEmpty);
          gate.complete();
          it.settle();
          expect(it.state.icons, isEmpty);
        });
      });
    }

    test('are not requested while nothing can be opened', () {
      withApps(apiWithIcons(), (it) {
        it.becomeUnhealthy();
        ask(it, chrome);
        expect(it.api.appIconCalls, isEmpty);
      });
    });
  });
}
