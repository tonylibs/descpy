import 'dart:async';

import 'package:descpy_app/core/api/device.dart';
import 'package:descpy_app/core/api/health_report.dart';
import 'package:descpy_app/core/api/sidecar_api.dart';

const pixel = Device(
  name: 'Pixel 8',
  serial: '1A2B3C4D',
  state: DeviceState.ready,
);

class FakeSidecarApi implements SidecarApi {
  FakeSidecarApi({
    this.health = const Healthy(),
    this.healthError,
    this.devices = const [pixel],
    this.devicesError,
    this.mirrorError,
  });

  HealthReport health;
  Exception? healthError;
  List<Device> devices;
  Exception? devicesError;
  Exception? mirrorError;

  /// When set, the matching call does not finish until it completes.
  Completer<void>? healthGate;
  Completer<void>? devicesGate;
  Completer<void>? mirrorGate;

  int healthCalls = 0;
  int devicesCalls = 0;
  final mirroredSerials = <String>[];

  @override
  Future<HealthReport> fetchHealth() async {
    healthCalls++;
    await healthGate?.future;
    if (healthError case final error?) throw error;
    return health;
  }

  @override
  Future<List<Device>> fetchDevices() async {
    devicesCalls++;
    await devicesGate?.future;
    if (devicesError case final error?) throw error;
    return devices;
  }

  @override
  Future<void> openMirror(String serial) async {
    mirroredSerials.add(serial);
    await mirrorGate?.future;
    if (mirrorError case final error?) throw error;
  }
}
