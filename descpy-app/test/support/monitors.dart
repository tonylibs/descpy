import 'package:descpy_app/core/application/device_monitor.dart';
import 'package:descpy_app/core/application/health_monitor.dart';
import 'package:descpy_app/core/domain/sidecar_state.dart';
import 'package:descpy_app/core/presentation/bloc/devices_bloc.dart';

import 'fake_app_sidecar.dart';
import 'fake_sidecar_api.dart';

/// Health and devices as the page follows them, for the test of a feature's bloc.
class Monitors {
  Monitors(FakeSidecarApi api) : devices = DeviceMonitor(api) {
    health = HealthMonitor(api, sidecar);
    _following = DevicesBloc(health: health, devices: devices)
      ..add(const DevicesStarted());
  }

  final sidecar = FakeSidecar(const SidecarRunning());
  late final HealthMonitor health;
  final DeviceMonitor devices;
  late final DevicesBloc _following;

  Future<void> close() async {
    await _following.close();
    health.dispose();
    devices.dispose();
  }
}
