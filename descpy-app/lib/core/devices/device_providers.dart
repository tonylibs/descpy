import 'package:descpy_app/core/domain/device.dart';
import 'package:descpy_app/core/domain/devices_state.dart';
import 'package:descpy_app/di/dependencies.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

// Temporary, for the features that don't have a bloc yet. They only forward
// `DeviceMonitor`, and are deleted once the last feature has moved.

final _devicesProvider = NotifierProvider<_DevicesNotifier, DevicesState>(
  _DevicesNotifier.new,
);

class _DevicesNotifier extends Notifier<DevicesState> {
  @override
  DevicesState build() {
    final monitor = ref.watch(deviceMonitorProvider);
    final changes = monitor.states.listen((next) => state = next);
    ref.onDispose(changes.cancel);
    return monitor.state;
  }
}

final readyDevicesProvider = Provider<List<Device>>(
  (ref) => ref.watch(_devicesProvider).ready,
);

final targetDeviceProvider = Provider<Device?>(
  (ref) => ref.watch(_devicesProvider.select((devices) => devices.target)),
);
