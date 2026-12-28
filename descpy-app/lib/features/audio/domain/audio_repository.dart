import 'package:descpy_app/features/audio/domain/sound_status.dart';

/// Failures are `SidecarException`s.
abstract interface class AudioRepository {
  /// The sound of a phone now, and then every change. It ends with an error, or
  /// when the sidecar stops.
  Stream<SoundStatus> watchSound(String serial);

  /// Returns before the sound plays.
  Future<void> startAudio(String serial);

  Future<void> stopAudio(String serial);

  /// Presses [button] once.
  Future<void> pressMediaButton(String serial, MediaButton button);
}
