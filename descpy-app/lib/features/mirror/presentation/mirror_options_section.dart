import 'package:descpy_app/core/domain/window_mode.dart';
import 'package:descpy_app/core/presentation/load_status.dart';
import 'package:descpy_app/core/presentation/window_mode_label.dart';
import 'package:descpy_app/core/ui/app_button.dart';
import 'package:descpy_app/core/ui/app_icon_button.dart';
import 'package:descpy_app/core/ui/button_styles.dart';
import 'package:descpy_app/core/ui/choice_group.dart';
import 'package:descpy_app/core/ui/labeled_field.dart';
import 'package:descpy_app/core/ui/tokens.dart';
import 'package:descpy_app/features/mirror/domain/mirror_draft.dart';
import 'package:descpy_app/features/mirror/domain/mirror_settings.dart';
import 'package:descpy_app/features/mirror/presentation/bloc/mirror_bloc.dart';
import 'package:descpy_app/features/mirror/presentation/mirror_labels.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:material_ui/material_ui.dart' show Icons;
import 'package:mix/mix.dart';

/// Dedicated option controls for the built-in Mirror feature.
class MirrorOptionsSection extends StatelessWidget {
  const MirrorOptionsSection({super.key});

  @override
  Widget build(BuildContext context) {
    return switch (context.select(
      (MirrorBloc bloc) => bloc.state.settingsStatus,
    )) {
      LoadStatus.none ||
      LoadStatus.loading => const _Message('Loading Mirror settings…'),
      LoadStatus.failed => _Failure(
        onRetry: () =>
            context.read<MirrorBloc>().add(const MirrorSettingsRequested()),
      ),
      LoadStatus.loaded => const _MirrorForm(),
    };
  }
}

class _MirrorForm extends StatelessWidget {
  const _MirrorForm();

  @override
  Widget build(BuildContext context) {
    final state = context.watch<MirrorBloc>().state;
    final settings = state.settings;
    if (settings == null) return const SizedBox.shrink();
    void edit(MirrorDraft changes) =>
        context.read<MirrorBloc>().add(MirrorEdited(changes));

    final screenHint = switch (state.displaysStatus) {
      LoadStatus.loading => 'Loading…',
      LoadStatus.failed => "Couldn't load screens from the device.",
      LoadStatus.none || LoadStatus.loaded => null,
    };

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        LabeledField(
          label: 'Screen',
          hint: screenHint,
          trailing: state.target.device == null
              ? null
              : AppIconButton(
                  icon: Icons.refresh,
                  tooltip: 'Refresh: Screen',
                  onPressed: state.displaysStatus == LoadStatus.loading
                      ? null
                      : () => context.read<MirrorBloc>().add(
                          const MirrorDisplaysRequested(),
                        ),
                ),
          child: ChoiceGroup<int>(
            label: 'Screen',
            choices: {
              for (final display in state.displays) display.id: display.label,
            },
            value: settings.displayId,
            onChanged: (value) => edit(MirrorDraft(displayId: value)),
          ),
        ),
        LabeledField(
          label: 'Quality',
          child: ChoiceGroup<MirrorQuality>(
            label: 'Quality',
            choices: {
              for (final quality in MirrorQuality.values)
                quality: quality.label,
            },
            value: settings.quality,
            onChanged: (value) => edit(MirrorDraft(quality: value)),
          ),
        ),
        LabeledField(
          label: 'Audio',
          child: ChoiceGroup<bool>(
            label: 'Audio',
            choices: const {true: 'On', false: 'Off'},
            value: settings.audio,
            onChanged: (value) => edit(MirrorDraft(audio: value)),
          ),
        ),
        LabeledField(
          label: 'Phone screen',
          child: ChoiceGroup<PhoneScreen>(
            label: 'Phone screen',
            choices: {for (final mode in PhoneScreen.values) mode: mode.label},
            value: settings.phoneScreen,
            onChanged: (value) => edit(MirrorDraft(phoneScreen: value)),
          ),
        ),
        LabeledField(
          label: 'Window',
          child: ChoiceGroup<WindowMode>(
            label: 'Window',
            choices: {for (final mode in WindowMode.values) mode: mode.label},
            value: settings.windowMode,
            onChanged: (value) => edit(MirrorDraft(windowMode: value)),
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
        const _Message("Couldn't load Mirror settings."),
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
