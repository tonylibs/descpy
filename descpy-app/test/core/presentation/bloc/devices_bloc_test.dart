import 'dart:async';

import 'package:descpy_app/core/application/device_monitor.dart';
import 'package:descpy_app/core/application/health_monitor.dart';
import 'package:descpy_app/core/domain/devices_state.dart';
import 'package:descpy_app/core/domain/health_report.dart';
import 'package:descpy_app/core/domain/sidecar_exception.dart';
import 'package:descpy_app/core/domain/sidecar_state.dart';
import 'package:descpy_app/core/presentation/bloc/devices_bloc.dart';
import 'package:fake_async/fake_async.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../../support/fake_app_sidecar.dart';
import '../../../support/fake_sidecar_api.dart';
import '../../../support/reported_errors.dart';

const unreachable = SidecarUnreachableException();
const adbFailed = SidecarResponseException('adb failed');
const second = Duration(seconds: 1);

/// Runs [body] with fake time and a bloc that has started.
///
/// A gate that [body] opens has to be set in [prepare]: made outside, it would not
/// use the fake time.
void withBloc(
  FakeSidecarApi api,
  void Function(FakeAsync async, DevicesBloc bloc, HealthMonitor health) body, {
  FakeSidecar? sidecar,
  void Function()? prepare,
}) {
  fakeAsync((async) {
    prepare?.call();
    final health = HealthMonitor(
      api,
      sidecar ?? FakeSidecar(const SidecarRunning()),
    );
    final devices = DeviceMonitor(api);
    final bloc = DevicesBloc(health: health, devices: devices)
      ..add(const DevicesStarted());
    async.elapse(Duration.zero);
    body(async, bloc, health);
    unawaited(bloc.close());
    health.dispose();
    devices.dispose();
    async.flushMicrotasks();
  });
}

void main() {
  test('follows the devices without checking health again', () {
    final api = FakeSidecarApi();
    withBloc(api, (async, bloc, _) {
      expect(bloc.state, const DevicesState(devices: [pixel]));
      expect(api.healthCalls, 1);
    });
  });

  test('asks for no devices before descpy is healthy', () {
    final api = FakeSidecarApi();
    void prepare() => api.healthGate = Completer();
    withBloc(api, prepare: prepare, (async, bloc, _) {
      expect(api.devicesCalls, 0);

      bloc.add(const DevicesRefreshRequested());
      async.elapse(second);
      expect(api.devicesCalls, 0);

      api.healthGate!.complete();
      async.elapse(Duration.zero);
      expect(bloc.state.devices, [pixel]);
    });
  });

  test('forgets the devices and the selection once unhealthy', () {
    final api = FakeSidecarApi();
    withBloc(api, (async, bloc, health) {
      bloc.add(const DeviceSelected(pixel));
      async.elapse(Duration.zero);
      api.health = const Unhealthy(reason: 'r', hint: 'h');
      health.check();
      async.elapse(second * 3);

      expect(bloc.state, const DevicesState());
      expect(api.watch.isCancelled, isTrue);
      expect(api.devicesCalls, 1);

      api.health = const Healthy();
      health.check();
      async.elapse(Duration.zero);
      expect(bloc.state, const DevicesState(devices: [pixel]));
    });
  });

  test('keeps the connection and the selection during a restart', () {
    final api = FakeSidecarApi(devices: const [pixel, galaxy]);
    final sidecar = FakeSidecar(const SidecarRunning());
    withBloc(api, sidecar: sidecar, (async, bloc, _) {
      bloc.add(const DeviceSelected(galaxy));
      async.elapse(Duration.zero);
      sidecar.become(const SidecarRestarting());
      async.elapse(Duration.zero);
      sidecar.become(const SidecarRunning());
      async.elapse(Duration.zero);

      expect(bloc.state.selected, galaxy);
      expect(api.devicesCalls, 1);
    });
  });

  test('refreshes', () {
    final api = FakeSidecarApi();
    withBloc(api, (async, bloc, _) {
      api.devices = const [galaxy];
      bloc.add(const DevicesRefreshRequested());
      async.elapse(Duration.zero);

      expect(bloc.state.devices, [galaxy]);
      expect(api.devicesCalls, 2);
    });
  });

  group('checks health', () {
    for (final (name, fail) in <(String, void Function(FakeDeviceWatch))>[
      ('the connection fails', (watch) => watch.fail(unreachable)),
      ('the sidecar ends the stream', (watch) => watch.end()),
      ('the sidecar reports an error', (watch) => watch.fail(adbFailed)),
    ]) {
      test('when $name before the first list', () {
        final api = FakeSidecarApi()..devicesGate = Completer();
        withBloc(api, (async, bloc, _) {
          fail(api.watch);
          async.elapse(Duration.zero);

          expect(bloc.state.error, isNotNull);
          expect(api.healthCalls, 2);
        });
      });
    }

    test('not while a lost connection keeps its list', () {
      final api = FakeSidecarApi();
      withBloc(api, (async, bloc, _) {
        api.devicesError = unreachable;
        api.watch.fail(unreachable);
        async.elapse(second * 5);

        expect(bloc.state.isReconnecting, isTrue);
        expect(api.healthCalls, 1);
      });
    });

    test('once per series of failures', () {
      final api = FakeSidecarApi(devicesError: adbFailed);
      withBloc(api, (async, bloc, _) {
        async.elapse(second * 3);
        expect(api.devicesCalls, 4);
        expect(api.healthCalls, 2);

        api.devicesError = null;
        async.elapse(second);
        expect(bloc.state.devices, [pixel]);

        api.watch.fail(adbFailed);
        async.elapse(Duration.zero);
        expect(api.healthCalls, 3);
      });
    });

    test('again when a refresh fails as well', () {
      final api = FakeSidecarApi(devicesError: adbFailed);
      withBloc(api, (async, bloc, _) {
        expect(api.healthCalls, 2);

        bloc.add(const DevicesRefreshRequested());
        async.elapse(Duration.zero);
        expect(api.healthCalls, 3);
      });
    });
  });

  test('reports an unexpected error once, and no expected one', () {
    final errors = reportedErrors();
    final api = FakeSidecarApi(devicesError: adbFailed);
    withBloc(api, (async, bloc, _) {
      expect(errors, isEmpty);

      api.devicesError = const FormatException('odd');
      bloc.add(const DevicesRefreshRequested());
      async.elapse(second * 3);
      expect(errors, [isA<FormatException>()]);
    });
  });
}
