import 'package:descpy_app/core/api/device.dart';
import 'package:descpy_app/core/api/health_report.dart';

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

  /// Completes once scrcpy was started, not once the device is mirrored.
  Future<void> openMirror(String serial);
}
