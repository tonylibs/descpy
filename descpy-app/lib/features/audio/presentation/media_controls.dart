import 'package:descpy_app/core/ui/app_icon_button.dart';
import 'package:descpy_app/core/ui/tokens.dart';
import 'package:descpy_app/features/audio/domain/sound_status.dart';
import 'package:descpy_app/features/audio/presentation/audio_labels.dart';
import 'package:flutter/widgets.dart';
import 'package:material_ui/material_ui.dart' show Icons;
import 'package:mix/mix.dart';

/// What plays on the phone, and the buttons for the app that plays it.
class MediaControls extends StatelessWidget {
  const MediaControls({
    required this.nowPlaying,
    required this.onPressed,
    super.key,
  });

  // A track can have 300 characters.
  static const _maxTrackLines = 3;
  static const _maxWidth = 480.0;

  static final _trackStyle = TextStyler()
      .style($labelText.mix())
      .maxLines(_maxTrackLines)
      .overflow(.ellipsis);
  static final _appStyle = TextStyler()
      .style($smallText.mix())
      .color($textMuted());

  /// Null if nothing is known, so that every button may work.
  final NowPlaying? nowPlaying;
  final ValueChanged<MediaButton> onPressed;

  @override
  Widget build(BuildContext context) {
    final track = nowPlaying?.track;
    final appText = _appText;
    return ConstrainedBox(
      constraints: const BoxConstraints(maxWidth: _maxWidth),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        spacing: 4,
        children: [
          if (track != null) StyledText(track, style: _trackStyle),
          if (appText.isNotEmpty) StyledText(appText, style: _appStyle),
          Wrap(
            spacing: 8,
            children: [
              for (final button in MediaButton.values)
                AppIconButton(
                  icon: _iconOf(button),
                  tooltip: button.label,
                  onPressed: nowPlaying?.buttons.contains(button) ?? true
                      ? () => onPressed(button)
                      : null,
                ),
            ],
          ),
        ],
      ),
    );
  }

  String get _appText => [
    ?nowPlaying?.app,
    ?switch (nowPlaying?.isPlaying) {
      true => 'Playing',
      false => 'Paused',
      null => null,
    },
  ].join(' · ');

  IconData _iconOf(MediaButton button) => switch (button) {
    MediaButton.previous => Icons.skip_previous,
    MediaButton.playPause =>
      nowPlaying?.isPlaying ?? true ? Icons.pause : Icons.play_arrow,
    MediaButton.next => Icons.skip_next,
  };
}
