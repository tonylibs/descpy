import 'package:descpy_app/core/api/device.dart';
import 'package:descpy_app/core/api/feature.dart';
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

  /// What descpy can run, in the order to show it. Contacts no device.
  Future<List<Feature>> fetchFeatures();

  /// What an option that depends on the device offers on this one.
  Future<DeviceChoices> fetchChoices({
    required String featureId,
    required String optionId,
    required String serial,
  });

  /// Completes once the feature was started, not once its window is open.
  ///
  /// [options] has values by option id. The sidecar remembers them.
  Future<void> runFeature({
    required String featureId,
    required String serial,
    required Map<String, String> options,
  });
}
