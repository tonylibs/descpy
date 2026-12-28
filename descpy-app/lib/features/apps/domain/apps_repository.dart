import 'dart:typed_data';

import 'package:descpy_app/features/apps/domain/device_app.dart';

/// The most icons fetched in one batch.
const maxAppIconBatch = 12;

/// The sidecar's part of Apps. Failures throw a `SidecarException`.
abstract interface class AppsRepository {
  /// The apps of one device that can be opened, by name. This can take long.
  Future<List<DeviceApp>> fetchDeviceApps(String serial);

  /// Reads available launcher icons for up to [maxAppIconBatch] listed apps.
  Future<Map<String, Uint8List>> fetchAppIcons(
    String serial,
    List<String> packages,
  );

  /// Opens an app of [serial] in a window of its own, with a user template or, if
  /// [templateId] is null, with Default. Completes once started.
  Future<void> runApp({
    required String serial,
    required String package,
    int? templateId,
  });
}
