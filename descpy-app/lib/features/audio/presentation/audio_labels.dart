import 'package:descpy_app/core/domain/device.dart';
import 'package:descpy_app/core/presentation/android_needed.dart';
import 'package:descpy_app/features/audio/domain/audio_support.dart';
import 'package:descpy_app/features/audio/domain/sound_status.dart';

/// Why [device] can't play its sound on the PC, for the user. Null when it may be
/// able to, or when there is no device.
String? audioUnavailableReason(Device? device) {
  if (device == null || !device.isTooOldForAudio) return null;
  return androidNeeded(device, '11');
}

extension SoundEndReasonLabel on SoundEndReason {
  String get label => switch (this) {
    SoundEndReason.couldNotStart =>
      "The sound couldn't be turned on. Check that the phone is connected, then "
          'try again.',
    SoundEndReason.unlockPhone =>
      "The sound couldn't be turned on. Unlock the phone, then try again.",
    SoundEndReason.disconnected =>
      'The phone was disconnected, so the sound was turned off.',
    SoundEndReason.stopped =>
      'The sound stopped unexpectedly. You can start it again.',
  };
}

extension MediaButtonLabel on MediaButton {
  String get label => switch (this) {
    MediaButton.previous => 'Previous',
    MediaButton.playPause => 'Play or pause',
    MediaButton.next => 'Next',
  };
}
