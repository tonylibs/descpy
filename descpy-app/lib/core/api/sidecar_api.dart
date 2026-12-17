import 'package:descpy_app/core/api/device.dart';
import 'package:descpy_app/core/api/health_report.dart';

/// The descpy-api calls the app uses. Failures throw a `SidecarException`.
abstract interface class SidecarApi {
  Future<HealthReport> fetchHealth();

  Future<List<Device>> fetchDevices();

  /// Completes once scrcpy was started, not once the device is mirrored.
  Future<void> openMirror(String serial);
}
