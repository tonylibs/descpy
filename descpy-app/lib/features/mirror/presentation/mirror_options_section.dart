import 'package:descpy_app/core/domain/window_mode.dart';
import 'package:descpy_app/core/presentation/window_mode_label.dart';
import 'package:descpy_app/core/ui/app_button.dart';
import 'package:descpy_app/core/ui/app_icon_button.dart';
import 'package:descpy_app/core/ui/button_styles.dart';
import 'package:descpy_app/core/ui/choice_group.dart';
import 'package:descpy_app/core/ui/labeled_field.dart';
import 'package:descpy_app/core/ui/tokens.dart';
import 'package:descpy_app/features/mirror/domain/mirror_settings.dart';
import 'package:descpy_app/features/mirror/mirror_providers.dart';
import 'package:descpy_app/features/mirror/presentation/mirror_labels.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart' show Icons;
import 'package:mix/mix.dart';

/// Dedicated option controls for the built-in Mirror feature.
class MirrorOptionsSection extends ConsumerWidget {
  const MirrorOptionsSection({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return switch (ref.watch(mirrorSettingsProvider)) {
      AsyncValue(isLoading: true) => const _Message('Loading Mirror settings…'),
      AsyncValue(hasError: true) => _Failure(
        onRetry: () => ref.invalidate(mirrorSettingsProvider),
      ),
      AsyncValue() => const _MirrorForm(),
    };
  }
}

class _MirrorForm extends ConsumerWidget {
  const _MirrorForm();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final settings = ref.watch(mirrorEffectiveSettingsProvider);
    if (settings == null) return const SizedBox.shrink();
    final screens = ref.watch(mirrorScreenChoicesProvider);
    final draft = ref.read(mirrorDraftProvider.notifier);

    final screenHint = switch (screens.loaded) {
      AsyncValue(isLoading: true) => 'Loading…',
      AsyncValue(hasError: true) => "Couldn't load screens from the device.",
      _ => null,
    };

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        LabeledField(
          label: 'Screen',
          hint: screenHint,
          trailing: screens.serial == null
              ? null
              : AppIconButton(
                  icon: Icons.refresh,
                  tooltip: 'Refresh: Screen',
                  onPressed: screens.loaded?.isLoading ?? false
                      ? null
                      : () => ref.invalidate(
                          deviceDisplaysProvider(screens.serial!),
                        ),
                ),
          child: ChoiceGroup<int>(
            label: 'Screen',
            choices: {
              for (final display in screens.displays) display.id: display.label,
            },
            value: screens.selectedId,
            onChanged: draft.setDisplayId,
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
            onChanged: draft.setQuality,
          ),
        ),
        LabeledField(
          label: 'Audio',
          child: ChoiceGroup<bool>(
            label: 'Audio',
            choices: const {true: 'On', false: 'Off'},
            value: settings.audio,
            onChanged: draft.setAudio,
          ),
        ),
        LabeledField(
          label: 'Phone screen',
          child: ChoiceGroup<PhoneScreen>(
            label: 'Phone screen',
            choices: {for (final mode in PhoneScreen.values) mode: mode.label},
            value: settings.phoneScreen,
            onChanged: draft.setPhoneScreen,
          ),
        ),
        LabeledField(
          label: 'Window',
          child: ChoiceGroup<WindowMode>(
            label: 'Window',
            choices: {for (final mode in WindowMode.values) mode: mode.label},
            value: settings.windowMode,
            onChanged: draft.setWindowMode,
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
