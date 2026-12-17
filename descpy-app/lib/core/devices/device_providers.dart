import 'package:descpy_app/core/api/device.dart';
import 'package:descpy_app/core/api/sidecar_api_provider.dart';
import 'package:descpy_app/core/api/sidecar_exception.dart';
import 'package:descpy_app/core/health/health_providers.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

/// The attached devices. Invalidate it to load them again.
///
/// Watch it only while `canMirrorProvider` is true. It is disposed otherwise, so
/// that becoming ready starts a new load without showing an outdated list.
final devicesProvider = FutureProvider.autoDispose<List<Device>>((ref) async {
  try {
    return await ref.watch(sidecarApiProvider).fetchDevices();
  } on SidecarException {
    // The service may have stopped, or a component may have broken.
    if (ref.mounted) ref.invalidate(healthProvider);
    rethrow;
  }
});

/// The serial the user chose last, even if that device is gone.
final selectedSerialProvider =
    NotifierProvider<SelectedSerialNotifier, String?>(
      SelectedSerialNotifier.new,
    );

class SelectedSerialNotifier extends Notifier<String?> {
  @override
  String? build() => null;

  void select(Device device) => state = device.serial;
}

/// The chosen device while it is attached and ready, otherwise null.
final selectedDeviceProvider = Provider.autoDispose<Device?>((ref) {
  final serial = ref.watch(selectedSerialProvider);
  final devices = switch (ref.watch(devicesProvider)) {
    // Comes first: a failed load still carries the previous list.
    AsyncValue(hasError: true) => const <Device>[],
    AsyncValue(:final value) => value ?? const <Device>[],
  };
  return devices
      .where((device) => device.isReady && device.serial == serial)
      .firstOrNull;
});
