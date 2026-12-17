import 'package:descpy_app/core/api/health_report.dart';

/// The descpy-api calls the app uses. Failures throw a `SidecarException`.
abstract interface class SidecarApi {
  Future<HealthReport> fetchHealth();

  /// Completes once scrcpy was started, not once a device is mirrored.
  Future<void> openMirror();
}
