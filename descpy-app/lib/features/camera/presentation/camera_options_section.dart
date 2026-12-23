import 'package:descpy_app/core/ui/app_button.dart';
import 'package:descpy_app/core/ui/button_styles.dart';
import 'package:descpy_app/core/ui/choice_group.dart';
import 'package:descpy_app/core/ui/labeled_field.dart';
import 'package:descpy_app/core/ui/tokens.dart';
import 'package:descpy_app/features/camera/camera_providers.dart';
import 'package:descpy_app/features/camera/domain/camera_settings.dart';
import 'package:descpy_app/features/camera/presentation/camera_hints.dart';
import 'package:descpy_app/features/camera/presentation/camera_labels.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:mix/mix.dart';

/// Option controls for the built-in Camera feature, and hints for its window.
class CameraOptionsSection extends ConsumerWidget {
  const CameraOptionsSection({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      spacing: 16,
      children: [
        switch (ref.watch(cameraSettingsProvider)) {
          AsyncValue(isLoading: true) => const _Message(
            'Loading Camera settings…',
          ),
          AsyncValue(hasError: true) => _Failure(
            onRetry: () => ref.invalidate(cameraSettingsProvider),
          ),
          AsyncValue() => const _CameraForm(),
        },
        const CameraHints(),
      ],
    );
  }
}

class _CameraForm extends ConsumerWidget {
  const _CameraForm();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final settings = ref.watch(cameraEffectiveSettingsProvider);
    if (settings == null) return const SizedBox.shrink();
    final draft = ref.read(cameraDraftProvider.notifier);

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
            onChanged: draft.setFacing,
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
            onChanged: draft.setQuality,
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
            onChanged: draft.setRotation,
          ),
        ),
        LabeledField(
          label: 'Phone microphone',
          child: ChoiceGroup<bool>(
            label: 'Phone microphone',
            choices: const {true: 'On', false: 'Off'},
            value: settings.microphone,
            onChanged: draft.setMicrophone,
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
