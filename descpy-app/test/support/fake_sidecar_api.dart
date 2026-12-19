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

  /// Every device stream asked for, oldest first.
  final watches = <FakeDeviceWatch>[];

  /// The device stream asked for last.
  FakeDeviceWatch get watch => watches.last;

  /// Starts each stream with [devices], or fails it with [devicesError], once
  /// [devicesGate] completes.
  @override
  Stream<List<Device>> watchDevices() {
    devicesCalls++;
    final watch = FakeDeviceWatch._();
    watches.add(watch);
    watch._controller.onListen = () async {
      await devicesGate?.future;
      if (watch.isCancelled) return;
      if (devicesError case final error?) return watch.fail(error);
      watch.push(devices);
    };
    return watch._controller.stream;
  }

  @override
  Future<void> openMirror(String serial) async {
    mirroredSerials.add(serial);
    await mirrorGate?.future;
    if (mirrorError case final error?) throw error;
  }
}

/// One device stream of [FakeSidecarApi], driven by the test.
class FakeDeviceWatch {
  FakeDeviceWatch._() {
    _controller.onCancel = () => _isCancelled = true;
  }

  final _controller = StreamController<List<Device>>();
  var _isCancelled = false;

  /// Whether the app stopped listening, which closes the connection.
  bool get isCancelled => _isCancelled;

  void push(List<Device> devices) => _controller.add(devices);

  /// Ends the stream with [error], as the API client does.
  void fail(Exception error) {
    _controller.addError(error);
    unawaited(_controller.close());
  }

  /// Ends the stream as the sidecar does on shutdown.
  void end() => unawaited(_controller.close());
}
