import 'package:descpy_app/core/data/sidecar_client.dart';
import 'package:descpy_app/core/data/sidecar_events.dart';
import 'package:descpy_app/features/audio/data/audio_json.dart';
import 'package:descpy_app/features/audio/domain/audio_repository.dart';
import 'package:descpy_app/features/audio/domain/sound_status.dart';

class HttpAudioRepository implements AudioRepository {
  const HttpAudioRepository(this._client);

  final SidecarClient _client;

  @override
  Stream<SoundStatus> watchSound(String serial) => watchSidecarEvents(_client, [
    'devices',
    serial,
    'audio',
    'events',
  ], parse: parseSoundStatus);

  @override
  Future<void> startAudio(String serial) =>
      _client.post(const ['audio', 'start'], body: {'serial': serial});

  @override
  Future<void> stopAudio(String serial) =>
      _client.post(const ['audio', 'stop'], body: {'serial': serial});

  @override
  Future<void> pressMediaButton(String serial, MediaButton button) =>
      _client.post(
        const ['audio', 'button'],
        body: {'serial': serial, 'button': button.apiValue},
      );
}
