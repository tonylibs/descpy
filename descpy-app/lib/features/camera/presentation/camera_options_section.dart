import 'package:descpy_app/core/presentation/load_status.dart';
import 'package:descpy_app/core/ui/app_button.dart';
import 'package:descpy_app/core/ui/button_styles.dart';
import 'package:descpy_app/core/ui/choice_group.dart';
import 'package:descpy_app/core/ui/labeled_field.dart';
import 'package:descpy_app/core/ui/tokens.dart';
import 'package:descpy_app/features/camera/domain/camera_draft.dart';
import 'package:descpy_app/features/camera/domain/camera_settings.dart';
import 'package:descpy_app/features/camera/presentation/bloc/camera_bloc.dart';
import 'package:descpy_app/features/camera/presentation/camera_hints.dart';
import 'package:descpy_app/features/camera/presentation/camera_labels.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:mix/mix.dart';

/// Option controls for the built-in Camera feature, and hints for its window.
class CameraOptionsSection extends StatelessWidget {
  const CameraOptionsSection({super.key});

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      spacing: 16,
      children: [
        switch (context.select(
          (CameraBloc bloc) => bloc.state.settingsStatus,
        )) {
          LoadStatus.none ||
          LoadStatus.loading => const _Message('Loading Camera settings…'),
          LoadStatus.failed => _Failure(
            onRetry: () =>
                context.read<CameraBloc>().add(const CameraSettingsRequested()),
          ),
          LoadStatus.loaded => const _CameraForm(),
        },
        const CameraHints(),
      ],
    );
  }
}

class _CameraForm extends StatelessWidget {
  const _CameraForm();

  @override
  Widget build(BuildContext context) {
    final settings = context.select((CameraBloc bloc) => bloc.state.settings);
    if (settings == null) return const SizedBox.shrink();
    void edit(CameraDraft changes) =>
        context.read<CameraBloc>().add(CameraEdited(changes));

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        LabeledField(
          label: 'Camera',
          child: ChoiceGroup<CameraFacing>(
            label: 'Camera',
            choices: {
              for (final facing in CameraFacing.values) facing: facing.label,
            },
            value: settings.facing,
            onChanged: (value) => edit(CameraDraft(facing: value)),
          ),
        ),
        LabeledField(
          label: 'Quality',
          child: ChoiceGroup<CameraQuality>(
            label: 'Quality',
            choices: {
              for (final quality in CameraQuality.values)
                quality: quality.label,
            },
            value: settings.quality,
            onChanged: (value) => edit(CameraDraft(quality: value)),
          ),
        ),
        LabeledField(
          label: 'Rotation',
          child: ChoiceGroup<CameraRotation>(
            label: 'Rotation',
            choices: {
              for (final rotation in CameraRotation.values)
                rotation: rotation.label,
            },
            value: settings.rotation,
            onChanged: (value) => edit(CameraDraft(rotation: value)),
          ),
        ),
        LabeledField(
          label: 'Phone microphone',
          child: ChoiceGroup<bool>(
            label: 'Phone microphone',
            choices: const {true: 'On', false: 'Off'},
            value: settings.microphone,
            onChanged: (value) => edit(CameraDraft(microphone: value)),
          ),
        ),
      ],
    );
  }
}

class _Failure extends StatelessWidget {
  const _Failure({required this.onRetry});

  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) {
    return Wrap(
      spacing: 16,
      runSpacing: 8,
      crossAxisAlignment: WrapCrossAlignment.center,
      children: [
        const _Message("Couldn't load Camera settings."),
        AppButton(
          label: 'Try again',
          style: outlinedButtonStyle($accent),
          onPressed: onRetry,
        ),
      ],
    );
  }
}

class _Message extends StatelessWidget {
  const _Message(this.text);

  static final _style = TextStyler().style($bodyText.mix()).color($textMuted());

  final String text;

  @override
  Widget build(BuildContext context) =>
      Semantics(liveRegion: true, child: StyledText(text, style: _style));
}
