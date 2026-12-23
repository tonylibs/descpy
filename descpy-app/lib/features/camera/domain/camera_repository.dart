import 'package:descpy_app/features/camera/domain/camera_settings.dart';

/// The sidecar's part of Camera. Failures throw a `SidecarException`.
abstract interface class CameraRepository {
  /// The last-used settings, or defaults on first use. Contacts no device.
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
