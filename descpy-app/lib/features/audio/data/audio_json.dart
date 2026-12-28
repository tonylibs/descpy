import 'package:descpy_app/core/data/json_values.dart';
import 'package:descpy_app/features/audio/domain/sound_status.dart';

extension MediaButtonJson on MediaButton {
  String get apiValue => switch (this) {
    MediaButton.previous => 'previous',
    MediaButton.playPause => 'play_pause',
    MediaButton.next => 'next',
  };
}

extension on SoundEndReason {
  String get apiValue => switch (this) {
    SoundEndReason.couldNotStart => 'could_not_start',
    SoundEndReason.unlockPhone => 'unlock_phone',
    SoundEndReason.disconnected => 'disconnected',
    SoundEndReason.stopped => 'stopped',
  };
}

SoundStatus parseSoundStatus(Object? body) {
  if (body case {
    'state': final Object? state,
    'reason': final Object? reason,
    'window_plays': final bool windowPlays,
    'now_playing': final Object? nowPlaying,
  }) {
    return SoundStatus(
      state: parseApiValue(state, SoundState.values, (it) => it.name),
      endReason: reason == null
          ? null
          : parseApiValue(reason, SoundEndReason.values, (it) => it.apiValue),
      windowPlays: windowPlays,
      nowPlaying: nowPlaying == null ? null : _parseNowPlaying(nowPlaying),
    );
  }
  throw const FormatException('invalid sound status');
}

NowPlaying _parseNowPlaying(Object body) {
  if (body case {
    'track': final String? track,
    'app': final String? app,
    'is_playing': final bool? isPlaying,
    'buttons': final List<Object?> buttons,
  }) {
    return NowPlaying(
      track: track,
      app: app,
      isPlaying: isPlaying,
      buttons: {
        for (final button in buttons)
          parseApiValue(button, MediaButton.values, (it) => it.apiValue),
      },
    );
  }
  throw const FormatException('invalid now playing');
}
