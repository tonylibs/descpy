import 'package:descpy_app/core/api/device.dart';
import 'package:descpy_app/core/api/sidecar_api_provider.dart';
import 'package:descpy_app/core/api/sidecar_exception.dart';
import 'package:descpy_app/core/devices/device_providers.dart';
import 'package:descpy_app/core/health/health_providers.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../support/fake_sidecar_api.dart';

const galaxy = Device(
  name: 'Galaxy S23',
  serial: 'R5CT1234',
  state: DeviceState.ready,
);

Future<ProviderContainer> containerWith(FakeSidecarApi api) async {
  final container = ProviderContainer.test(
    retry: (_, _) => null,
    overrides: [sidecarApiProvider.overrideWithValue(api)],
  );
  container
    ..listen(healthProvider, (_, _) {})
    ..listen(selectedDeviceProvider, (_, _) {});
  await pumpEventQueue();
  return container;
}

void main() {
  test('checks health once after a failed load', () async {
    final api = FakeSidecarApi(
      devicesError: const SidecarResponseException('adb failed'),
    );
    final container = await containerWith(api);

    expect(container.read(devicesProvider).hasError, isTrue);
    expect(api.healthCalls, 2);
    expect(api.devicesCalls, 1);
  });

  test('does not check health again after a successful load', () async {
    final api = FakeSidecarApi();
    await containerWith(api);

    expect(api.healthCalls, 1);
  });

  test('selects nothing by itself, then one device at a time', () async {
    final container = await containerWith(
      FakeSidecarApi(devices: const [pixel, galaxy]),
    );
    final selection = container.read(selectedSerialProvider.notifier);
    expect(container.read(selectedDeviceProvider), isNull);

    selection.select(pixel);
    expect(container.read(selectedDeviceProvider)?.serial, pixel.serial);

    selection.select(galaxy);
    expect(container.read(selectedDeviceProvider)?.serial, galaxy.serial);
  });

  for (final (name, change) in <(String, void Function(FakeSidecarApi))>[
    ('is unplugged', (api) => api.devices = const [galaxy]),
    (
      'is no longer ready',
      (api) => api.devices = [
        Device(
          name: pixel.name,
          serial: pixel.serial,
          state: DeviceState.offline,
        ),
      ],
    ),
    (
      'can no longer be listed',
      (api) => api.devicesError = const SidecarResponseException('adb failed'),
    ),
  ]) {
    test('has no selection when the selected device $name', () async {
      final api = FakeSidecarApi();
      final container = await containerWith(api);
      container.read(selectedSerialProvider.notifier).select(pixel);
      expect(container.read(selectedDeviceProvider), isNotNull);

      change(api);
      container.invalidate(devicesProvider);
      await pumpEventQueue();

      expect(container.read(selectedDeviceProvider), isNull);
    });
  }
}
