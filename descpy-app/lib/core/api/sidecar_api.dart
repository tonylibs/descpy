import 'dart:typed_data';

import 'package:descpy_app/core/domain/device.dart';
import 'package:descpy_app/core/domain/health_report.dart';
import 'package:descpy_app/features/apps/domain/device_app.dart';
import 'package:descpy_app/features/camera/domain/camera_settings.dart';
import 'package:descpy_app/features/dex/domain/dex_settings.dart';
import 'package:descpy_app/features/mirror/domain/device_display.dart';
import 'package:descpy_app/features/mirror/domain/mirror_settings.dart';

/// The most icons fetched by the local API in one batch.
const maxAppIconBatch = 12;

/// The descpy-api calls the app uses. Failures throw a `SidecarException`.
abstract interface class SidecarApi {
  Future<HealthReport> fetchHealth();

  /// The attached devices now and after every change, by serial.
  ///
  /// The stream fails with a `SidecarUnreachableException` when the connection
  /// can't be made, breaks or stays silent, and with a `SidecarResponseException`
  /// when the sidecar answers with an error or something unreadable. It ends
  /// without an error when the sidecar ends it. Cancel it to close the connection.
  Stream<List<Device>> watchDevices();

  /// The active displays of one device, main screen first.
  Future<List<DeviceDisplay>> fetchDeviceDisplays(String serial);

  /// The apps of one device that can be opened, by name. This can take long.
  Future<List<DeviceApp>> fetchDeviceApps(String serial);

  /// Reads available launcher icons for up to [maxAppIconBatch] listed apps.
  Future<Map<String, Uint8List>> fetchAppIcons(
    String serial,
    List<String> packages,
  );

  /// Opens an app of [serial] in a window of its own. Completes once started.
  Future<void> runApp({required String serial, required String package});

  /// The last-used Mirror settings, or defaults on first use. Contacts no device.
  Future<MirrorSettings> fetchMirrorSettings();

  /// Starts Mirror on [serial] and remembers [settings]. Completes once started.
  Future<void> runMirror({
    required String serial,
    required MirrorSettings settings,
  });

  /// The last-used Dex settings, or defaults on first use. Contacts no device.
  Future<DexSettings> fetchDexSettings();

  /// Starts Dex on [serial] and remembers [settings]. Completes once started.
  Future<void> runDex({required String serial, required DexSettings settings});

  /// The last-used Camera settings, or defaults on first use. Contacts no device.
  Future<CameraSettings> fetchCameraSettings();

  /// Opens a camera of [serial] and remembers [settings].
  ///
  /// Completes after about 10 seconds without a failure, or fails with a message
  /// that tells the user what to try.
  Future<void> runCamera({
    required String serial,
    required CameraSettings settings,
  });
}
