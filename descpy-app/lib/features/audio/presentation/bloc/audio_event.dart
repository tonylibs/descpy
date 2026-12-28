part of 'audio_bloc.dart';

sealed class AudioEvent {
  const AudioEvent();
}

/// The user sees Audio from now on.
class AudioOpened extends AudioEvent {
  const AudioOpened();
}

/// The user left Audio. The sound goes on.
class AudioClosed extends AudioEvent {
  const AudioClosed();
}

class AudioStartRequested extends AudioEvent {
  const AudioStartRequested();
}

class AudioStopRequested extends AudioEvent {
  const AudioStopRequested();
}

class AudioButtonPressed extends AudioEvent {
  const AudioButtonPressed(this.serial, this.button);

  /// The phone that the user saw, which may not be the chosen one any more when
  /// it is the turn of this press.
  final String serial;
  final MediaButton button;
}

/// Follows the sound of the device in the state from now on, or nothing.
class _FollowRequested extends AudioEvent {
  const _FollowRequested();
}
