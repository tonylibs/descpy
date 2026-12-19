import 'package:descpy_app/core/api/feature.dart';
import 'package:descpy_app/core/ui/selectable_row.dart';
import 'package:descpy_app/core/ui/tokens.dart';
import 'package:flutter/widgets.dart';
import 'package:material_ui/material_ui.dart' show Icons;
import 'package:mix/mix.dart';

/// The features to choose from: two next to each other when there is room,
/// otherwise one per row.
class FeatureCards extends StatelessWidget {
  const FeatureCards({
    required this.features,
    required this.chosen,
    required this.onChoose,
    super.key,
  });

  static const _spacing = 8.0;
  static const _minCardWidth = 260.0;

  final List<Feature> features;
  final Feature chosen;
  final ValueChanged<Feature> onChoose;

  @override
  Widget build(BuildContext context) {
    final scale = MediaQuery.textScalerOf(context).scale(1);
    return LayoutBuilder(
      builder: (context, constraints) {
        final width = constraints.maxWidth;
        final fitsTwo = width >= 2 * _minCardWidth * scale + _spacing;
        return Wrap(
          spacing: _spacing,
          runSpacing: _spacing,
          children: [
            for (final feature in features)
              SizedBox(
                key: ValueKey(feature.id),
                width: fitsTwo ? (width - _spacing) / 2 : width,
                child: SelectableRow(
                  isSelected: feature.id == chosen.id,
                  onSelect: () => onChoose(feature),
                  child: _content(feature),
                ),
              ),
          ],
        );
      },
    );
  }

  Widget _content(Feature feature) {
    return Row(
      children: [
        Expanded(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              StyledText(
                feature.name,
                style: TextStyler().style($titleText.mix()),
              ),
              StyledText(
                feature.description,
                style: TextStyler().style($smallText.mix()).color($textMuted()),
              ),
            ],
          ),
        ),
        const SizedBox(width: 12),
        // Always takes its room, so that choosing doesn't move the text.
        Visibility.maintain(
          visible: feature.id == chosen.id,
          child: StyledIcon(
            icon: Icons.check,
            style: IconStyler().color($accent()),
          ),
        ),
      ],
    );
  }
}
