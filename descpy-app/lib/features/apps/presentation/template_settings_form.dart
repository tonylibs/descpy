import 'package:descpy_app/core/ui/app_dropdown.dart';
import 'package:descpy_app/core/ui/app_switch.dart';
import 'package:descpy_app/core/ui/choice_group.dart';
import 'package:descpy_app/core/ui/choice_tiles.dart';
import 'package:descpy_app/core/ui/labeled_field.dart';
import 'package:descpy_app/core/ui/tokens.dart';
import 'package:descpy_app/features/apps/domain/app_template.dart';
import 'package:descpy_app/features/apps/presentation/template_labels.dart';
import 'package:flutter/widgets.dart';
import 'package:material_ui/material_ui.dart' show Icons;
import 'package:mix/mix.dart';

/// Every setting of a template except its name, in three groups.
class TemplateSettingsForm extends StatelessWidget {
  const TemplateSettingsForm({
    required this.settings,
    required this.onChanged,
    super.key,
  });

  final TemplateSettings settings;
  final ValueChanged<TemplateSettings> onChanged;

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const _GroupTitle('Window'),
        LabeledField(
          label: 'Starting size',
          child: ChoiceTiles<StartingSize>(
            label: 'Starting size',
            choices: {
              for (final size in StartingSize.values)
                size: (icon: _iconOf(size), text: size.label),
            },
            value: settings.startingSize,
            onChanged: (size) =>
                onChanged(settings.copyWith(startingSize: size)),
          ),
        ),
        _choices(
          'When closed',
          {for (final choice in OnClose.values) choice: choice.label},
          settings.onClose,
          (choice) => onChanged(settings.copyWith(onClose: choice)),
        ),
        const _GroupTitle('App'),
        _choices(
          'On open',
          {for (final choice in OnOpen.values) choice: choice.label},
          settings.onOpen,
          (choice) => onChanged(settings.copyWith(onOpen: choice)),
          hint: settings.onOpen == OnOpen.restart
              ? 'Unsaved work in the app will be lost.'
              : null,
        ),
        _choices(
          'On-screen keyboard',
          {for (final choice in TemplateKeyboard.values) choice: choice.label},
          settings.keyboard,
          (choice) => onChanged(settings.copyWith(keyboard: choice)),
        ),
        const _GroupTitle('Sound and picture'),
        LabeledField(
          label: 'Audio',
          child: AppSwitch(
            label: 'Audio',
            isOn: settings.audio,
            onChanged: (isOn) => onChanged(settings.copyWith(audio: isOn)),
          ),
        ),
        LabeledField(
          label: 'Quality',
          child: AppSelect<TemplateQuality>(
            label: 'Quality',
            choices: {
              for (final quality in TemplateQuality.values)
                quality: quality.label,
            },
            value: settings.quality,
            onChanged: (quality) =>
                onChanged(settings.copyWith(quality: quality)),
          ),
        ),
      ],
    );
  }

  static IconData _iconOf(StartingSize size) => switch (size) {
    StartingSize.phone => Icons.smartphone,
    StartingSize.tablet => Icons.tablet,
    StartingSize.fullHd => Icons.monitor,
    StartingSize.quadHd => Icons.tv,
  };

  Widget _choices<T>(
    String label,
    Map<T, String> choices,
    T value,
    ValueChanged<T> onChanged, {
    String? hint,
  }) => LabeledField(
    label: label,
    hint: hint,
    child: ChoiceGroup<T>(
      label: label,
      choices: choices,
      value: value,
      onChanged: onChanged,
    ),
  );
}

class _GroupTitle extends StatelessWidget {
  const _GroupTitle(this.text);

  final String text;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(top: 24),
      child: Semantics(
        header: true,
        child: StyledText(
          text,
          style: TextStyler().style($titleText.mix()).color($text()),
        ),
      ),
    );
  }
}
