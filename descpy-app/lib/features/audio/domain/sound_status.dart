import 'package:equatable/equatable.dart';

/// Whether Audio plays the sound of a phone.
enum SoundState {
  off,

  /// Turned on, but the sound doesn't play yet.
  connecting,
  playing,

  /// Ended by itself.
  ended,
}

/// Why the sound ended by itself.
enum SoundEndReason {
  couldNotStart,

  /// It couldn't start on Android 11, where the phone has to be unlocked.
  unlockPhone,
  disconnected,
  stopped,
}

/// The buttons for the app that plays on the phone.
enum MediaButton { previous, playPause, next }

/// What plays in the app that gets the media buttons.
class NowPlaying extends Equatable {
  const NowPlaying({
    this.track,
    this.app,
    this.isPlaying,
    this.buttons = const {...MediaButton.values},
  });

  /// Usually the title, the artist and the album. Null when unknown.
  final String? track;

  /// The name of the app. Null while it isn't known.
  final String? app;

  /// False if paused. Null if the app doesn't say.
  final bool? isPlaying;

  /// The buttons that the app supports.
  final Set<MediaButton> buttons;

  @override
  List<Object?> get props => [track, app, isPlaying, buttons];

  /// Keeps the track out of logs.
  @override
  bool get stringify => false;
}

/// The sound of a phone, as the sidecar reports it.
class SoundStatus extends Equatable {
  const SoundStatus({
    this.state = SoundState.off,
    this.endReason,
    this.windowPlays = false,
    this.nowPlaying,
  });

  final SoundState state;

  /// Null unless the sound ended by itself.
  final SoundEndReason? endReason;

  /// Whether an open window plays the sound, so that it goes on without Audio.
  final bool windowPlays;

  /// Null if the sound doesn't play, or if nothing is known.
  final NowPlaying? nowPlaying;

  bool get isOn =>
      state == SoundState.connecting || state == SoundState.playing;

  @override
  List<Object?> get props => [state, endReason, windowPlays, nowPlaying];

  @override
  bool get stringify => false;
}
