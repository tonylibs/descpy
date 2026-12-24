import 'package:descpy_app/core/domain/window_mode.dart';
import 'package:descpy_app/core/presentation/load_status.dart';
import 'package:descpy_app/core/presentation/window_mode_label.dart';
import 'package:descpy_app/core/ui/app_button.dart';
import 'package:descpy_app/core/ui/button_styles.dart';
import 'package:descpy_app/core/ui/choice_group.dart';
import 'package:descpy_app/core/ui/labeled_field.dart';
import 'package:descpy_app/core/ui/tokens.dart';
import 'package:descpy_app/features/dex/domain/dex_draft.dart';
import 'package:descpy_app/features/dex/domain/dex_settings.dart';
import 'package:descpy_app/features/dex/presentation/bloc/dex_bloc.dart';
import 'package:descpy_app/features/dex/presentation/dex_labels.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:mix/mix.dart';

/// Dedicated option controls for the built-in Dex feature.
class DexOptionsSection extends StatelessWidget {
  const DexOptionsSection({super.key});

  @override
  Widget build(BuildContext context) {
    return switch (context.select(
      (DexBloc bloc) => bloc.state.settingsStatus,
    )) {
      LoadStatus.none ||
      LoadStatus.loading => const _Message('Loading Dex settings…'),
      LoadStatus.failed => _Failure(
        onRetry: () =>
            context.read<DexBloc>().add(const DexSettingsRequested()),
      ),
      LoadStatus.loaded => const _DexForm(),
    };
  }
}

class _DexForm extends StatelessWidget {
  const _DexForm();

  @override
  Widget build(BuildContext context) {
    final settings = context.select((DexBloc bloc) => bloc.state.settings);
    if (settings == null) return const SizedBox.shrink();
    void edit(DexDraft changes) =>
        context.read<DexBloc>().add(DexEdited(changes));

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        LabeledField(
          label: 'Resolution',
          child: ChoiceGroup<DexResolution>(
            label: 'Resolution',
            choices: {
              for (final resolution in DexResolution.values)
                resolution: resolution.label,
            },
            value: settings.resolution,
            onChanged: (value) => edit(DexDraft(resolution: value)),
          ),
        ),
        LabeledField(
          label: 'When the window closes',
          child: ChoiceGroup<DexOnClose>(
            label: 'When the window closes',
            choices: {
              for (final onClose in DexOnClose.values) onClose: onClose.label,
            },
            value: settings.onClose,
            onChanged: (value) => edit(DexDraft(onClose: value)),
          ),
        ),
        LabeledField(
          label: 'Audio',
          child: ChoiceGroup<bool>(
            label: 'Audio',
            choices: const {true: 'On', false: 'Off'},
            value: settings.audio,
            onChanged: (value) => edit(DexDraft(audio: value)),
          ),
        ),
        LabeledField(
          label: 'Window',
          child: ChoiceGroup<WindowMode>(
            label: 'Window',
            choices: {for (final mode in WindowMode.values) mode: mode.label},
            value: settings.windowMode,
            onChanged: (value) => edit(DexDraft(windowMode: value)),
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
        const _Message("Couldn't load Dex settings."),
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
