import 'package:descpy_app/core/presentation/run_blocked_reason.dart';
import 'package:descpy_app/core/ui/app_button.dart';
import 'package:descpy_app/core/ui/button_styles.dart';
import 'package:descpy_app/core/ui/tokens.dart';
import 'package:descpy_app/features/audio/domain/sound_status.dart';
import 'package:descpy_app/features/audio/presentation/audio_labels.dart';
import 'package:descpy_app/features/audio/presentation/bloc/audio_bloc.dart';
import 'package:descpy_app/features/audio/presentation/media_controls.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:material_ui/material_ui.dart' show Icons;
import 'package:mix/mix.dart';

/// Turns the sound of the phone on and off, and controls what plays.
class AudioSection extends StatelessWidget {
  const AudioSection({super.key});

  static const _hint = 'The phone itself is silent while this plays.';
  static const _windowPlays =
      'The sound goes on for the open window of this phone.';

  static final _textStyle = TextStyler().style($bodyText.mix());
  static final _hintStyle = TextStyler()
      .style($smallText.mix())
      .color($textMuted());

  @override
  Widget build(BuildContext context) {
    final state = context.watch<AudioBloc>().state;
    final AudioState(:device, :sound, :error) = state;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      spacing: 12,
      children: [
        // Wraps so that the texts move below the button in a narrow window.
        Wrap(
          spacing: 16,
          runSpacing: 8,
          crossAxisAlignment: WrapCrossAlignment.center,
          children: [
            _switch(context, state),
            if (_deviceText(state) case final text?)
              StyledText(text, style: _textStyle),
            Semantics(liveRegion: true, child: _status(state)),
          ],
        ),
        if (error != null)
          Semantics(
            liveRegion: true,
            child: StyledText(error, style: _textStyle.color($danger())),
          ),
        if (state.isPlaying && device != null)
          MediaControls(
            nowPlaying: sound?.nowPlaying,
            onPressed: (button) => context.read<AudioBloc>().add(
              AudioButtonPressed(device.serial, button),
            ),
          ),
        StyledText(_hint, style: _hintStyle),
      ],
    );
  }

  /// One button for both, so that it keeps the keyboard focus.
  Widget _switch(BuildContext context, AudioState state) {
    final bloc = context.read<AudioBloc>();
    final isOn = state.isStarting || (state.sound?.isOn ?? false);
    if (isOn) {
      return AppButton(
        label: 'Stop',
        leadingIcon: Icons.stop,
        style: outlinedButtonStyle($accent),
        onPressed: state.canStop
            ? () => bloc.add(const AudioStopRequested())
            : null,
      );
    }
    final isAvailable = audioUnavailableReason(state.target.device) == null;
    return AppButton(
      label: 'Start',
      leadingIcon: Icons.play_arrow,
      style: primaryButtonStyle,
      onPressed: state.canStart && isAvailable
          ? () => bloc.add(const AudioStartRequested())
          : null,
    );
  }

  /// The phone, or why Audio can't be turned on.
  String? _deviceText(AudioState state) {
    final AudioState(:target, :device, :sound) = state;
    final isOn = sound?.isOn ?? false;
    final blockedReason =
        runBlockedReason(target) ?? audioUnavailableReason(target.device);
    if (blockedReason != null && !isOn) return blockedReason;
    return device == null ? null : 'Audio on ${device.name}';
  }

  Widget _status(AudioState state) {
    final sound = state.sound;
    final (text, color) = switch (sound?.state) {
      _ when state.isConnecting => ('Connecting…', $textMuted),
      SoundState.playing => ('Sound is on', $accent),
      SoundState.ended => (sound?.endReason?.label, $danger),
      _ when sound?.windowPlays ?? false => (_windowPlays, $textMuted),
      _ => (null, $textMuted),
    };
    if (text == null) return const SizedBox.shrink();
    return StyledText(text, style: _textStyle.color(color()));
  }
}
