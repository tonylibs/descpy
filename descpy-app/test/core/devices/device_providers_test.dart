import 'dart:async';

import 'package:descpy_app/core/api/sidecar_api_provider.dart';
import 'package:descpy_app/core/devices/device_providers.dart';
import 'package:descpy_app/core/domain/device.dart';
import 'package:descpy_app/core/domain/sidecar_exception.dart';
import 'package:descpy_app/core/health/health_providers.dart';
import 'package:fake_async/fake_async.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../support/fake_sidecar_api.dart';

const galaxy = Device(
  name: 'Galaxy S23',
  serial: 'R5CT1234',
  state: DeviceState.ready,
);
const offlinePixel = Device(
  name: 'Pixel 8',
  serial: '1A2B3C4D',
  state: DeviceState.offline,
);
const unreachable = SidecarUnreachableException();
const adbFailed = SidecarResponseException('adb failed');
const second = Duration(seconds: 1);

/// Runs [body] with fake time and a container that watches the devices like the
/// devices section does.
void withDevices(
  FakeSidecarApi api,
  void Function(FakeAsync async, ProviderContainer container) body,
) {
  fakeAsync((async) {
    final container = ProviderContainer.test(
      retry: (_, _) => null,
      overrides: [sidecarApiProvider.overrideWithValue(api)],
    );
    container
      ..listen(healthProvider, (_, _) {})
      ..listen(devicesProvider, (_, _) {})
      ..listen(selectedDeviceProvider, (_, _) {});
    async.elapse(Duration.zero);
    body(async, container);
    container.dispose();
  });
}

extension on ProviderContainer {
  AsyncValue<DeviceList> get devices => read(devicesProvider);

  List<Device>? get shown => devices.value?.devices;

  bool get isReconnecting => devices.value?.isReconnecting ?? false;
}

void main() {
  test('shows the first list without checking health again', () {
    final api = FakeSidecarApi();
    withDevices(api, (async, container) {
      expect(container.shown, [pixel]);
      expect(container.isReconnecting, isFalse);
      expect(api.healthCalls, 1);
    });
  });

  test('shows each new list', () {
    final api = FakeSidecarApi();
    withDevices(api, (async, container) {
      api.watch.push(const [pixel, galaxy]);
      async.elapse(Duration.zero);

      expect(container.shown, [pixel, galaxy]);
      expect(api.devicesCalls, 1);
    });
  });

  for (final (name, fail) in <(String, void Function(FakeDeviceWatch))>[
    ('the connection fails', (watch) => watch.fail(unreachable)),
    ('the sidecar ends the stream', (watch) => watch.end()),
    ('the sidecar reports an error', (watch) => watch.fail(adbFailed)),
  ]) {
    test('fails, checks health and retries when $name first', () {
      final api = FakeSidecarApi()..devicesGate = Completer();
      withDevices(api, (async, container) {
        fail(api.watch);
        async.elapse(Duration.zero);

        expect(container.devices.hasError, isTrue);
        expect(api.healthCalls, 2);

        async.elapse(second - const Duration(milliseconds: 1));
        expect(api.devicesCalls, 1);
        api.devicesGate = null;
        async.elapse(const Duration(milliseconds: 1));
        expect(api.devicesCalls, 2);
        expect(container.devices.hasError, isFalse);
        expect(container.shown, [pixel]);
      });
    });
  }

  for (final (name, fail) in <(String, void Function(FakeDeviceWatch))>[
    ('the connection fails', (watch) => watch.fail(unreachable)),
    ('the sidecar ends the stream', (watch) => watch.end()),
  ]) {
    test('keeps the list and reconnects when $name later', () {
      final api = FakeSidecarApi();
      withDevices(api, (async, container) {
        fail(api.watch);
        async.elapse(Duration.zero);

        expect(container.devices.hasError, isFalse);
        expect(container.shown, [pixel]);
        expect(container.isReconnecting, isTrue);
        expect(api.healthCalls, 1);

        api.devices = const [galaxy];
        async.elapse(second);
        expect(api.devicesCalls, 2);
        expect(container.shown, [galaxy]);
        expect(container.isReconnecting, isFalse);
      });
    });
  }

  test('keeps reconnecting about every second while the service is away', () {
    final api = FakeSidecarApi();
    withDevices(api, (async, container) {
      api.devicesError = unreachable;
      api.watch.fail(unreachable);
      async.elapse(second * 5);

      expect(api.devicesCalls, 6);
      expect(container.isReconnecting, isTrue);
      expect(api.healthCalls, 1);
    });
  });

  test(
    'drops the list and checks health when the sidecar reports an error',
    () {
      final api = FakeSidecarApi();
      withDevices(api, (async, container) {
        api.watch.fail(adbFailed);
        async.elapse(Duration.zero);

        expect(container.devices.error, adbFailed);
        expect(api.healthCalls, 2);
      });
    },
  );

  test('checks health once per series of failures', () {
    final api = FakeSidecarApi(devicesError: adbFailed);
    withDevices(api, (async, container) {
      async.elapse(second * 3);
      expect(api.devicesCalls, 4);
      expect(api.healthCalls, 2);

      api.devicesError = null;
      async.elapse(second);
      expect(container.shown, [pixel]);

      api.watch.fail(adbFailed);
      async.elapse(Duration.zero);
      expect(api.healthCalls, 3);
    });
  });

  test('closes the connection and stops retrying once disposed', () {
    final api = FakeSidecarApi();
    fakeAsync((async) {
      final container = ProviderContainer.test(
        overrides: [sidecarApiProvider.overrideWithValue(api)],
      );
      final subscription = container.listen(devicesProvider, (_, _) {});
      async.elapse(Duration.zero);
      api.watch.fail(unreachable);
      async.elapse(Duration.zero);

      subscription.close();
      async.elapse(second * 3);

      expect(api.devicesCalls, 1);

      final again = container.listen(devicesProvider, (_, _) {});
      async.elapse(Duration.zero);
      again.close();
      async.elapse(Duration.zero);
      expect(api.watch.isCancelled, isTrue);
      container.dispose();
    });
  });

  test('refreshing starts a new connection', () {
    final api = FakeSidecarApi();
    withDevices(api, (async, container) {
      final first = api.watch;
      container.invalidate(devicesProvider);
      async.elapse(Duration.zero);

      expect(first.isCancelled, isTrue);
      expect(api.devicesCalls, 2);
      expect(container.shown, [pixel]);
    });
  });

  group('selection', () {
    test('selects nothing by itself, then one device at a time', () {
      final api = FakeSidecarApi(devices: const [pixel, galaxy]);
      withDevices(api, (async, container) {
        final selection = container.read(selectedSerialProvider.notifier);
        expect(container.read(selectedDeviceProvider), isNull);

        selection.select(pixel);
        expect(container.read(selectedDeviceProvider), pixel);

        selection.select(galaxy);
        expect(container.read(selectedDeviceProvider), galaxy);
      });
    });

    for (final (name, change) in <(String, void Function(FakeDeviceWatch))>[
      ('is unplugged', (watch) => watch.push(const [galaxy])),
      ('is no longer ready', (watch) => watch.push(const [offlinePixel])),
      ('can no longer be listed', (watch) => watch.fail(adbFailed)),
    ]) {
      test('is cleared for good when the selected device $name', () {
        final api = FakeSidecarApi();
        withDevices(api, (async, container) {
          container.read(selectedSerialProvider.notifier).select(pixel);
          change(api.watch);
          async.elapse(second);

          expect(container.read(selectedSerialProvider), isNull);

          api.devicesError = null;
          async.elapse(second);
          api.watch.push(const [pixel]);
          async.elapse(Duration.zero);
          expect(container.read(selectedDeviceProvider), isNull);
        });
      });
    }

    test('stays while reconnecting and after', () {
      final api = FakeSidecarApi();
      withDevices(api, (async, container) {
        container.read(selectedSerialProvider.notifier).select(pixel);
        api.watch.fail(unreachable);
        async.elapse(Duration.zero);

        expect(container.isReconnecting, isTrue);
        expect(container.read(selectedDeviceProvider), pixel);

        async.elapse(second);
        expect(container.isReconnecting, isFalse);
        expect(container.read(selectedDeviceProvider), pixel);
      });
    });

    test('stays while refreshing', () {
      final api = FakeSidecarApi()..devicesGate = Completer();
      withDevices(api, (async, container) {
        api.devicesGate!.complete();
        async.elapse(Duration.zero);
        container.read(selectedSerialProvider.notifier).select(pixel);
        api.devicesGate = Completer();

        container.invalidate(devicesProvider);
        async.elapse(Duration.zero);
        expect(container.devices.isLoading, isTrue);
        expect(container.read(selectedSerialProvider), pixel.serial);

        api.devicesGate!.complete();
        async.elapse(Duration.zero);
        expect(container.read(selectedDeviceProvider), pixel);
      });
    });
  });
}
