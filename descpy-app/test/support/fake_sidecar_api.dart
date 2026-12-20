import 'dart:async';

import 'package:descpy_app/core/api/device.dart';
import 'package:descpy_app/core/api/feature.dart';
import 'package:descpy_app/core/api/health_report.dart';
import 'package:descpy_app/core/api/sidecar_api.dart';

const pixel = Device(
  name: 'Pixel 8',
  serial: '1A2B3C4D',
  state: DeviceState.ready,
);

const mirror = Feature(
  id: 'mirror',
  name: 'Mirror',
  description: 'Show and control a screen of your phone.',
  options: [
    FeatureOption(
      id: 'screen',
      name: 'Screen',
      choices: [mainScreen],
      value: '0',
      dependsOnDevice: true,
    ),
    FeatureOption(
      id: 'quality',
      name: 'Quality',
      choices: [
        Choice(value: 'best', name: 'Best'),
        Choice(value: 'balanced', name: 'Balanced'),
        Choice(value: 'low', name: 'Low bandwidth'),
      ],
      value: 'balanced',
    ),
  ],
);

const dex = Feature(
  id: 'dex',
  name: 'Dex',
  description: 'Use your phone as a desktop, on a new screen.',
  options: [
    FeatureOption(
      id: 'on-close',
      name: 'When the window closes',
      choices: [
        Choice(value: 'move', name: 'Move apps to the phone'),
        Choice(value: 'close', name: 'Close apps'),
      ],
      value: 'close',
    ),
  ],
);

const mainScreen = Choice(value: '0', name: 'Main screen');
const secondScreen = Choice(value: '2', name: 'Screen 2 (1280x720)');

/// What a run was asked to do.
typedef FakeRun = ({
  String featureId,
  String serial,
  Map<String, String> options,
});

class FakeSidecarApi implements SidecarApi {
  FakeSidecarApi({
    this.health = const Healthy(),
    this.healthError,
    this.devices = const [pixel],
    this.devicesError,
    this.features = const [mirror, dex],
    this.screens = const {},
    this.runError,
  });

  HealthReport health;
  Exception? healthError;
  List<Device> devices;
  Exception? devicesError;
  List<Feature> features;
  Exception? featuresError;

  /// The screens of each device by serial; others have only the main screen.
  Map<String, DeviceChoices> screens;
  Exception? choicesError;
  Exception? runError;

  /// When set, the matching call does not finish until it completes.
  Completer<void>? healthGate;
  Completer<void>? devicesGate;
  Completer<void>? featuresGate;

  /// Gates by serial.
  Map<String, Completer<void>> choicesGates = {};
  Completer<void>? runGate;

  int healthCalls = 0;
  int devicesCalls = 0;
  int featuresCalls = 0;

  /// The serial of each device that was asked for its choices.
  final choicesCalls = <String>[];
  final runs = <FakeRun>[];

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
  Future<List<Feature>> fetchFeatures() async {
    featuresCalls++;
    await featuresGate?.future;
    if (featuresError case final error?) throw error;
    return features;
  }

  @override
  Future<DeviceChoices> fetchChoices({
    required String featureId,
    required String optionId,
    required String serial,
  }) async {
    choicesCalls.add(serial);
    await choicesGates[serial]?.future;
    if (choicesError case final error?) throw error;
    return screens[serial] ??
        const DeviceChoices(choices: [mainScreen], value: '0');
  }

  @override
  Future<void> runFeature({
    required String featureId,
    required String serial,
    required Map<String, String> options,
  }) async {
    runs.add((featureId: featureId, serial: serial, options: options));
    await runGate?.future;
    if (runError case final error?) throw error;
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
