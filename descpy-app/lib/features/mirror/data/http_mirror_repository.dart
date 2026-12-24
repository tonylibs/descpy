import 'package:descpy_app/core/data/sidecar_client.dart';
import 'package:descpy_app/features/mirror/data/mirror_json.dart';
import 'package:descpy_app/features/mirror/domain/device_display.dart';
import 'package:descpy_app/features/mirror/domain/mirror_repository.dart';
import 'package:descpy_app/features/mirror/domain/mirror_settings.dart';

class HttpMirrorRepository implements MirrorRepository {
  const HttpMirrorRepository(this._client);

  final SidecarClient _client;

  @override
  Future<MirrorSettings> fetchMirrorSettings() =>
      _client.get(const ['mirror', 'settings'], parse: parseMirrorSettings);

  @override
  Future<List<DeviceDisplay>> fetchDeviceDisplays(String serial) =>
      _client.get(['devices', serial, 'displays'], parse: parseDisplays);

  @override
  Future<void> runMirror({
    required String serial,
    required MirrorSettings settings,
  }) => _client.post(const [
    'mirror',
    'run',
  ], body: mirrorRunJson(serial, settings));
}
