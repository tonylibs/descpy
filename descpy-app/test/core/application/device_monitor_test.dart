import 'dart:async';

import 'package:descpy_app/core/application/device_monitor.dart';
import 'package:descpy_app/core/domain/device.dart';
import 'package:descpy_app/core/domain/devices_state.dart';
import 'package:descpy_app/core/domain/sidecar_exception.dart';
import 'package:fake_async/fake_async.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../support/fake_sidecar_api.dart';

const offlinePixel = Device(
  name: 'Pixel 8',
  serial: '1A2B3C4D',
  state: DeviceState.offline,
);
const unreachable = SidecarUnreachableException();
const adbFailed = SidecarResponseException('adb failed');
const second = Duration(seconds: 1);

/// Runs [body] with fake time and a monitor that follows the devices.
///
/// A gate that [body] opens has to be set in [prepare]: made outside, it would not
/// use the fake time.
void withDevices(
  FakeSidecarApi api,
  void Function(FakeAsync async, DeviceMonitor monitor) body, {
  void Function()? prepare,
}) {
  fakeAsync((async) {
    prepare?.call();
    final monitor = DeviceMonitor(api)..follow();
    async.elapse(Duration.zero);
    body(async, monitor);
    monitor.dispose();
  });
}

void main() {
  test('follows nothing by itself', () async {
    final api = FakeSidecarApi();
    final monitor = DeviceMonitor(api);
    addTearDown(monitor.dispose);
    await pumpEventQueue();

    expect(monitor.state, const DevicesState());
    expect(api.devicesCalls, 0);
  });

  test('is loading until the first list arrives', () {
    final api = FakeSidecarApi();
    void prepare() => api.devicesGate = Completer();
    withDevices(api, prepare: prepare, (async, monitor) {
      expect(monitor.state, const DevicesState(isLoading: true));

      api.devicesGate!.complete();
      async.elapse(Duration.zero);
      expect(monitor.state, const DevicesState(devices: [pixel]));
    });
  });

  test('shows each new list', () {
    final api = FakeSidecarApi();
    withDevices(api, (async, monitor) {
      api.watch.push(const [pixel, galaxy]);
      async.elapse(Duration.zero);

      expect(monitor.state.devices, [pixel, galaxy]);
      expect(api.devicesCalls, 1);
    });
  });

  for (final (name, fail) in <(String, void Function(FakeDeviceWatch))>[
    ('the connection fails', (watch) => watch.fail(unreachable)),
    ('the sidecar ends the stream', (watch) => watch.end()),
    ('the sidecar reports an error', (watch) => watch.fail(adbFailed)),
  ]) {
    test('fails and retries when $name first', () {
      final api = FakeSidecarApi()..devicesGate = Completer();
      withDevices(api, (async, monitor) {
        fail(api.watch);
        async.elapse(Duration.zero);

        expect(monitor.state.error, isNotNull);
        expect(monitor.state.isLoading, isFalse);

        async.elapse(second - const Duration(milliseconds: 1));
        expect(api.devicesCalls, 1);
        api.devicesGate = null;
        async.elapse(const Duration(milliseconds: 1));
        expect(api.devicesCalls, 2);
        expect(monitor.state, const DevicesState(devices: [pixel]));
      });
    });
  }

  for (final (name, fail) in <(String, void Function(FakeDeviceWatch))>[
    ('the connection fails', (watch) => watch.fail(unreachable)),
    ('the sidecar ends the stream', (watch) => watch.end()),
  ]) {
    test('keeps the list and reconnects when $name later', () {
      final api = FakeSidecarApi();
      withDevices(api, (async, monitor) {
        fail(api.watch);
        async.elapse(Duration.zero);

        expect(
          monitor.state,
          const DevicesState(devices: [pixel], isReconnecting: true),
        );

        api.devices = const [galaxy];
        async.elapse(second);
        expect(api.devicesCalls, 2);
        expect(monitor.state, const DevicesState(devices: [galaxy]));
      });
    });
  }

  test('keeps reconnecting about every second while the service is away', () {
    final api = FakeSidecarApi();
    withDevices(api, (async, monitor) {
      api.devicesError = unreachable;
      api.watch.fail(unreachable);
      async.elapse(second * 5);

      expect(api.devicesCalls, 6);
      expect(monitor.state.isReconnecting, isTrue);
    });
  });

  test('drops the list when the sidecar reports an error', () {
    final api = FakeSidecarApi();
    withDevices(api, (async, monitor) {
      api.watch.fail(adbFailed);
      async.elapse(Duration.zero);

      expect(monitor.state, const DevicesState(error: adbFailed));
    });
  });

  test('knows where an error comes from', () {
    final api = FakeSidecarApi();
    withDevices(api, (async, monitor) {
      final trace = StackTrace.current;
      api.watch.fail(const FormatException('odd'), trace);
      async.elapse(Duration.zero);

      expect(monitor.state.stackTrace, same(trace));
    });
  });

  test('stopping forgets everything and ends the retrying', () {
    final api = FakeSidecarApi();
    withDevices(api, (async, monitor) {
      monitor.select(pixel);
      api.watch.fail(unreachable);
      async.elapse(Duration.zero);

      monitor.stop();
      async.elapse(second * 3);

      expect(api.devicesCalls, 1);
      expect(monitor.state, const DevicesState());
    });
  });

  test('stopping closes the connection', () {
    final api = FakeSidecarApi();
    withDevices(api, (async, monitor) {
      monitor.stop();
      async.elapse(Duration.zero);
      expect(api.watch.isCancelled, isTrue);

      monitor.follow();
      async.elapse(Duration.zero);
      expect(monitor.state, const DevicesState(devices: [pixel]));
    });
  });

  test('disposing closes the connection and ends the states', () {
    final api = FakeSidecarApi();
    withDevices(api, (async, monitor) {
      var hasEnded = false;
      monitor.states.listen((_) {}, onDone: () => hasEnded = true);

      monitor.dispose();
      async.elapse(second * 3);

      expect(api.watch.isCancelled, isTrue);
      expect(api.devicesCalls, 1);
      expect(hasEnded, isTrue);
    });
  });

  group('refreshing', () {
    test('starts a new connection', () {
      final api = FakeSidecarApi();
      withDevices(api, (async, monitor) {
        final first = api.watch;
        monitor.refresh();
        async.elapse(Duration.zero);

        expect(first.isCancelled, isTrue);
        expect(api.devicesCalls, 2);
        expect(monitor.state, const DevicesState(devices: [pixel]));
      });
    });

    test('keeps what is shown until the new list arrives', () {
      final api = FakeSidecarApi();
      withDevices(api, (async, monitor) {
        api
          ..devicesGate = Completer()
          ..devices = const [galaxy];
        monitor.refresh();
        async.elapse(Duration.zero);
        expect(
          monitor.state,
          const DevicesState(devices: [pixel], isLoading: true),
        );

        api.devicesGate!.complete();
        async.elapse(Duration.zero);
        expect(monitor.state, const DevicesState(devices: [galaxy]));
      });
    });

    test('drops the old list when the service cannot be reached', () {
      final api = FakeSidecarApi();
      withDevices(api, (async, monitor) {
        api.devicesError = unreachable;
        monitor.refresh();
        async.elapse(Duration.zero);

        expect(monitor.state, const DevicesState(error: unreachable));
      });
    });

    test('replaces a retry that is waiting', () {
      final api = FakeSidecarApi(devicesError: adbFailed);
      withDevices(api, (async, monitor) {
        api.devicesError = null;
        monitor.refresh();
        async.elapse(second * 3);

        expect(api.devicesCalls, 2);
      });
    });
  });

  group('selection', () {
    test('selects nothing by itself, then one device at a time', () {
      final api = FakeSidecarApi(devices: const [pixel, galaxy]);
      withDevices(api, (async, monitor) {
        expect(monitor.state.selected, isNull);
        expect(monitor.state.target, isNull);

        monitor.select(pixel);
        expect(monitor.state.selected, pixel);

        monitor.select(galaxy);
        expect(monitor.state.selected, galaxy);
        expect(monitor.state.target, galaxy);
      });
    });

    test('the only ready device is the target without being selected', () {
      final api = FakeSidecarApi();
      withDevices(api, (async, monitor) {
        expect(monitor.state.selected, isNull);
        expect(monitor.state.target, pixel);
      });
    });

    test('ignores a device that is not ready any more', () {
      final api = FakeSidecarApi(devices: const [offlinePixel]);
      withDevices(api, (async, monitor) {
        monitor.select(pixel);
        expect(monitor.state.selectedSerial, isNull);
      });
    });

    for (final (name, change) in <(String, void Function(FakeDeviceWatch))>[
      ('is unplugged', (watch) => watch.push(const [galaxy])),
      ('is no longer ready', (watch) => watch.push(const [offlinePixel])),
      ('can no longer be listed', (watch) => watch.fail(adbFailed)),
    ]) {
      test('is cleared for good when the selected device $name', () {
        final api = FakeSidecarApi();
        withDevices(api, (async, monitor) {
          monitor.select(pixel);
          change(api.watch);
          async.elapse(second);
          expect(monitor.state.selectedSerial, isNull);

          api.watch.push(const [pixel]);
          async.elapse(Duration.zero);
          expect(monitor.state.devices, [pixel]);
          expect(monitor.state.selected, isNull);
        });
      });
    }

    test('stays while reconnecting and after', () {
      final api = FakeSidecarApi();
      withDevices(api, (async, monitor) {
        monitor.select(pixel);
        api.watch.fail(unreachable);
        async.elapse(Duration.zero);
        expect(monitor.state.isReconnecting, isTrue);
        expect(monitor.state.selected, pixel);

        async.elapse(second);
        expect(monitor.state.isReconnecting, isFalse);
        expect(monitor.state.selected, pixel);
      });
    });

    test('stays while refreshing', () {
      final api = FakeSidecarApi();
      withDevices(api, (async, monitor) {
        monitor.select(pixel);
        api.devicesGate = Completer();
        monitor.refresh();
        async.elapse(Duration.zero);
        expect(monitor.state.isLoading, isTrue);
        expect(monitor.state.selected, pixel);

        api.devicesGate!.complete();
        async.elapse(Duration.zero);
        expect(monitor.state.isLoading, isFalse);
        expect(monitor.state.selected, pixel);
      });
    });
  });
}
