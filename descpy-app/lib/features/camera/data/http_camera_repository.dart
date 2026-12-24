import 'package:descpy_app/core/data/sidecar_client.dart';
import 'package:descpy_app/features/camera/data/camera_json.dart';
import 'package:descpy_app/features/camera/domain/camera_repository.dart';
import 'package:descpy_app/features/camera/domain/camera_settings.dart';

class HttpCameraRepository implements CameraRepository {
  const HttpCameraRepository(this._client);

  // The sidecar watches the camera for 10 seconds, after up to two for asking the
  // phone for its Android version, and nine for the last start of scrcpy there.
  static const _runTimeout = Duration(seconds: 30);

  final SidecarClient _client;

  @override
  Future<CameraSettings> fetchCameraSettings() =>
      _client.get(const ['camera', 'settings'], parse: parseCameraSettings);

  @override
  Future<void> runCamera({
    required String serial,
    required CameraSettings settings,
  }) => _client.post(
    const ['camera', 'run'],
    body: cameraRunJson(serial, settings),
    timeout: _runTimeout,
  );
}
