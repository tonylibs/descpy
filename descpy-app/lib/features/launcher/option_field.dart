import 'package:descpy_app/core/ui/app_icon_button.dart';
import 'package:descpy_app/core/ui/choice_group.dart';
import 'package:descpy_app/core/ui/tokens.dart';
import 'package:descpy_app/features/launcher/feature_providers.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart' show Icons;
import 'package:mix/mix.dart';

/// One option: its name and choices and, if they come from the device, how
/// loading them went and a button to load them again.
class OptionField extends StatelessWidget {
  const OptionField({
    required this.option,
    required this.onPick,
    required this.onRefresh,
    super.key,
  });

  static const _minWideWidth = 560.0;
  static const _nameWidth = 180.0;
  static const _rowHeight = 40.0;

  static final _nameStyle = TextStyler()
      .style($labelText.mix())
      .color($textMuted());
  static final _hintStyle = TextStyler()
      .style($smallText.mix())
      .color($textMuted());

  final ShownOption option;
  final ValueChanged<String> onPick;
  final VoidCallback onRefresh;

  @override
  Widget build(BuildContext context) {
    final scale = MediaQuery.textScalerOf(context).scale(1);
    return LayoutBuilder(
      builder: (context, constraints) {
        final isWide = constraints.maxWidth >= _minWideWidth * scale;
        if (!isWide) {
          return Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [_name(), _choices()],
          );
        }
        return Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            SizedBox(width: _nameWidth * scale, child: _name()),
            Expanded(child: _choices()),
          ],
        );
      },
    );
  }

  Widget _name() {
    return ConstrainedBox(
      constraints: const BoxConstraints(minHeight: _rowHeight),
      child: Row(
        children: [
          // The group of choices already has this name.
          Flexible(
            child: ExcludeSemantics(
              child: StyledText(option.name, style: _nameStyle),
            ),
          ),
          if (option.deviceChoices case final loaded?)
            AppIconButton(
              icon: Icons.refresh,
              tooltip: 'Refresh: ${option.name}',
              onPressed: loaded.isLoading ? null : onRefresh,
            ),
        ],
      ),
    );
  }

  Widget _choices() {
    final hint = switch (option.deviceChoices) {
      // Comes first: loading again keeps the previous error.
      AsyncValue(isLoading: true) => 'Loading…',
      AsyncValue(hasError: true) => "Couldn't load these from the device.",
      _ => null,
    };
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        ChoiceGroup<String>(
          label: option.name,
          choices: {
            for (final choice in option.choices) choice.value: choice.name,
          },
          value: option.value,
          onChanged: onPick,
        ),
        if (hint != null)
          Semantics(
            liveRegion: true,
            child: StyledText(hint, style: _hintStyle),
          ),
      ],
    );
  }
}
