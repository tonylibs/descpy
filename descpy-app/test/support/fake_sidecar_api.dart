import 'dart:async';
import 'dart:math';
import 'dart:typed_data';

import 'package:descpy_app/core/domain/device.dart';
import 'package:descpy_app/core/domain/devices_repository.dart';
import 'package:descpy_app/core/domain/health_report.dart';
import 'package:descpy_app/core/domain/health_repository.dart';
import 'package:descpy_app/features/apps/domain/app_template.dart';
import 'package:descpy_app/features/apps/domain/apps_repository.dart';
import 'package:descpy_app/features/apps/domain/device_app.dart';
import 'package:descpy_app/features/apps/domain/template_draft.dart';
import 'package:descpy_app/features/apps/domain/template_list.dart';
import 'package:descpy_app/features/apps/domain/templates_repository.dart';
import 'package:descpy_app/features/audio/domain/audio_repository.dart';
import 'package:descpy_app/features/audio/domain/sound_status.dart';
import 'package:descpy_app/features/camera/domain/camera_repository.dart';
import 'package:descpy_app/features/camera/domain/camera_settings.dart';
import 'package:descpy_app/features/dex/domain/dex_repository.dart';
import 'package:descpy_app/features/dex/domain/dex_settings.dart';
import 'package:descpy_app/features/mirror/domain/device_display.dart';
import 'package:descpy_app/features/mirror/domain/mirror_repository.dart';
import 'package:descpy_app/features/mirror/domain/mirror_settings.dart';

const pixel = Device(
  name: 'Pixel 8',
  serial: '1A2B3C4D',
  state: DeviceState.ready,
);

const galaxy = Device(
  name: 'Galaxy S23',
  serial: 'R5CT1234',
  state: DeviceState.ready,
);

const mainDisplay = DeviceDisplay(id: 0, size: '1080x2400');
const secondDisplay = DeviceDisplay(id: 2, size: '1280x720');

typedef FakeAppRun = ({String serial, String package, int? templateId});
typedef FakeTemplateSave = ({int? id, TemplateDraft draft});
typedef FakeMirrorRun = ({String serial, MirrorSettings settings});
typedef FakeDexRun = ({String serial, DexSettings settings});
typedef FakeCameraRun = ({String serial, CameraSettings settings});

/// Every repository in one, as one sidecar answers all of them.
class FakeSidecarApi
    implements
        HealthRepository,
        DevicesRepository,
        MirrorRepository,
        DexRepository,
        CameraRepository,
        AppsRepository,
        TemplatesRepository,
        AudioRepository {
  FakeSidecarApi({
    this.health = const Healthy(),
    this.healthError,
    this.devices = const [pixel],
    this.devicesError,
    this.mirrorSettings = const MirrorSettings(),
    this.mirrorSettingsError,
    this.dexSettings = const DexSettings(),
    this.dexSettingsError,
    this.cameraSettings = const CameraSettings(),
    this.cameraSettingsError,
    this.displays = const {},
    this.displaysError,
    this.mirrorRunError,
    this.dexRunError,
    this.cameraRunError,
    this.apps = const {},
    this.appsError,
    this.appRunError,
    this.templates = const TemplateList(),
    this.templatesError,
  });

  HealthReport health;
  Exception? healthError;
  List<Device> devices;
  Exception? devicesError;

  MirrorSettings mirrorSettings;
  Exception? mirrorSettingsError;
  DexSettings dexSettings;
  Exception? dexSettingsError;
  CameraSettings cameraSettings;
  Exception? cameraSettingsError;

  /// Active displays per serial; others default to `[DeviceDisplay.main]`.
  Map<String, List<DeviceDisplay>> displays;
  Exception? displaysError;

  Exception? mirrorRunError;
  Exception? dexRunError;
  Exception? cameraRunError;

  /// Apps per serial; others have none.
  Map<String, List<DeviceApp>> apps;
  Exception? appsError;
  Exception? appRunError;

  /// What the sidecar has stored. Saving, deleting and picking change it.
  TemplateList templates;
  Exception? templatesError;
  Exception? templateSaveError;
  Exception? templateDeleteError;
  Exception? templateSelectError;

  /// When set, the matching call waits until it completes.
  Completer<void>? healthGate;
  Completer<void>? devicesGate;
  Completer<void>? mirrorSettingsGate;
  Completer<void>? dexSettingsGate;
  Completer<void>? cameraSettingsGate;

  /// Display listing gates by serial.
  Map<String, Completer<void>> displaysGates = {};
  Completer<void>? mirrorRunGate;
  Completer<void>? dexRunGate;
  Completer<void>? cameraRunGate;
  Completer<void>? appsGate;
  Completer<void>? templatesGate;
  Completer<void>? templateSaveGate;
  Completer<void>? templateDeleteGate;
  Completer<void>? templateSelectGate;

  /// App launch gates by package.
  Map<String, Completer<void>> appRunGates = {};

  int healthCalls = 0;
  int devicesCalls = 0;
  int mirrorSettingsCalls = 0;
  int dexSettingsCalls = 0;
  int cameraSettingsCalls = 0;
  int templatesCalls = 0;

  /// Serials requested for display listing, in call order.
  final displaysCalls = <String>[];

  /// Serials whose apps were listed, in call order.
  final appsCalls = <String>[];

  /// Successful icons, keyed by device then package. Empty means no helper.
  final appIcons = <String, Map<String, Uint8List>>{};
  final appIconCalls = <({String serial, List<String> packages})>[];
  Completer<void>? appIconsGate;
  Exception? appIconsError;
  final appRuns = <FakeAppRun>[];
  final templateSaves = <FakeTemplateSave>[];
  final templateDeletes = <int>[];
  final templateSelects = <int>[];
  final mirrorRuns = <FakeMirrorRun>[];
  final dexRuns = <FakeDexRun>[];
  final cameraRuns = <FakeCameraRun>[];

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
  Future<List<DeviceDisplay>> fetchDeviceDisplays(String serial) async {
    displaysCalls.add(serial);
    await displaysGates[serial]?.future;
    if (displaysError case final error?) throw error;
    return displays[serial] ?? const [DeviceDisplay.main];
  }

  @override
  Future<List<DeviceApp>> fetchDeviceApps(String serial) async {
    appsCalls.add(serial);
    await appsGate?.future;
    if (appsError case final error?) throw error;
    return apps[serial] ?? const [];
  }

  @override
  Future<Map<String, Uint8List>> fetchAppIcons(
    String serial,
    List<String> packages,
  ) async {
    appIconCalls.add((serial: serial, packages: List.of(packages)));
    if (appIconsGate case final gate?) await gate.future;
    if (appIconsError case final error?) throw error;
    final icons = appIcons[serial] ?? const <String, Uint8List>{};
    return {
      for (final package in packages)
        if (icons[package] case final Uint8List png) package: png,
    };
  }

  @override
  Future<void> runApp({
    required String serial,
    required String package,
    int? templateId,
  }) async {
    appRuns.add((serial: serial, package: package, templateId: templateId));
    await appRunGates[package]?.future;
    if (appRunError case final error?) throw error;
  }

  /// The sound per serial, for new streams; others are off.
  final sounds = <String, SoundStatus>{};

  /// Every sound stream asked for, oldest first.
  final soundWatches = <FakeSoundWatch>[];

  /// The open sound streams.
  Iterable<FakeSoundWatch> get openSoundWatches =>
      soundWatches.where((watch) => !watch.isClosed);

  /// The changes of Audio asked for, in call order, such as `start 1A2B3C4D`.
  final audioCalls = <String>[];
  Completer<void>? audioStartGate;
  Completer<void>? audioStopGate;
  Completer<void>? audioButtonGate;
  Exception? audioStartError;
  Exception? audioStopError;
  Exception? audioButtonError;

  /// When set, new sound streams fail with it.
  Exception? soundError;

  /// Changes the sound of a phone, as the sidecar reports it.
  void pushSound(String serial, SoundStatus sound) {
    sounds[serial] = sound;
    for (final watch in openSoundWatches) {
      if (watch.serial == serial) watch._controller.add(sound);
    }
  }

  @override
  Stream<SoundStatus> watchSound(String serial) {
    final watch = FakeSoundWatch._(serial);
    soundWatches.add(watch);
    if (soundError case final error?) {
      watch.fail(error);
    } else {
      watch._controller.add(sounds[serial] ?? const SoundStatus());
    }
    return watch._controller.stream;
  }

  @override
  Future<void> startAudio(String serial) async {
    audioCalls.add('start $serial');
    await audioStartGate?.future;
    if (audioStartError case final error?) throw error;
  }

  @override
  Future<void> stopAudio(String serial) async {
    audioCalls.add('stop $serial');
    await audioStopGate?.future;
    if (audioStopError case final error?) throw error;
  }

  @override
  Future<void> pressMediaButton(String serial, MediaButton button) async {
    audioCalls.add('${button.name} $serial');
    await audioButtonGate?.future;
    if (audioButtonError case final error?) throw error;
  }

  @override
  Future<TemplateList> fetchTemplates() async {
    templatesCalls++;
    // As the sidecar would answer: with what was stored when it was asked.
    final answer = templates;
    await templatesGate?.future;
    if (templatesError case final error?) throw error;
    return answer;
  }

  @override
  Future<TemplateSaveResult> saveTemplate(
    TemplateDraft draft, {
    int? id,
  }) async {
    templateSaves.add((id: id, draft: draft));
    await templateSaveGate?.future;
    if (templateSaveError case final error?) throw error;
    final name = draft.name.trim();
    final isTaken = templates.templates.any(
      (other) =>
          other.id != id && other.name.toLowerCase() == name.toLowerCase(),
    );
    if (isTaken) return const TemplateNameTaken();
    final ids = templates.templates.map((template) => template.id);
    final saved = AppTemplate(
      id: id ?? ids.reduce(max) + 1,
      name: name,
      settings: draft.settings,
    );
    templates = templates.withSaved(saved);
    return TemplateSaved(saved);
  }

  @override
  Future<void> deleteTemplate(int id) async {
    templateDeletes.add(id);
    await templateDeleteGate?.future;
    if (templateDeleteError case final error?) throw error;
    templates = templates.without(id);
  }

  @override
  Future<void> selectTemplate(int id) async {
    templateSelects.add(id);
    await templateSelectGate?.future;
    if (templateSelectError case final error?) throw error;
    templates = templates.withSelected(id);
  }

  @override
  Future<MirrorSettings> fetchMirrorSettings() async {
    mirrorSettingsCalls++;
    await mirrorSettingsGate?.future;
    if (mirrorSettingsError case final error?) throw error;
    return mirrorSettings;
  }

  @override
  Future<void> runMirror({
    required String serial,
    required MirrorSettings settings,
  }) async {
    mirrorRuns.add((serial: serial, settings: settings));
    await mirrorRunGate?.future;
    if (mirrorRunError case final error?) throw error;
  }

  @override
  Future<DexSettings> fetchDexSettings() async {
    dexSettingsCalls++;
    await dexSettingsGate?.future;
    if (dexSettingsError case final error?) throw error;
    return dexSettings;
  }

  @override
  Future<void> runDex({
    required String serial,
    required DexSettings settings,
  }) async {
    dexRuns.add((serial: serial, settings: settings));
    await dexRunGate?.future;
    if (dexRunError case final error?) throw error;
  }

  @override
  Future<CameraSettings> fetchCameraSettings() async {
    cameraSettingsCalls++;
    await cameraSettingsGate?.future;
    if (cameraSettingsError case final error?) throw error;
    return cameraSettings;
  }

  @override
  Future<void> runCamera({
    required String serial,
    required CameraSettings settings,
  }) async {
    cameraRuns.add((serial: serial, settings: settings));
    await cameraRunGate?.future;
    if (cameraRunError case final error?) throw error;
  }
}

/// One sound stream of [FakeSidecarApi].
class FakeSoundWatch {
  FakeSoundWatch._(this.serial) {
    _controller.onCancel = () => _isClosed = true;
  }

  final String serial;
  final _controller = StreamController<SoundStatus>();
  var _isClosed = false;

  /// Whether the app stopped listening or the stream ended.
  bool get isClosed => _isClosed;

  /// Ends the stream with [error], as the API client does.
  void fail(Exception error) {
    _controller.addError(error);
    end();
  }

  /// Ends the stream as the sidecar does on shutdown.
  void end() {
    _isClosed = true;
    unawaited(_controller.close());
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
  void fail(Exception error, [StackTrace? stackTrace]) {
    _controller.addError(error, stackTrace);
    unawaited(_controller.close());
  }

  /// Ends the stream as the sidecar does on shutdown.
  void end() => unawaited(_controller.close());
}
