import 'package:descpy_app/core/ui/tokens.dart';
import 'package:flutter/widgets.dart';
import 'package:mix/mix.dart';

enum HealthStatusKind {
  starting('Starting…', $outline),
  reconnecting('Reconnecting…', $outline),
  checking('Checking…', $outline),
  ready('Ready', $ready),
  issue('Issue', $issue);

  const HealthStatusKind(this.label, this.color);

  final String label;
  final ColorToken color;
}

/// The readiness shown next to the app name. The text alone carries the meaning.
class HealthStatus extends StatelessWidget {
  const HealthStatus(this.kind, {super.key});

  static const _dotSize = 10.0;

  final HealthStatusKind kind;

  @override
  Widget build(BuildContext context) {
    return RowBox(
      style: FlexBoxStyler().mainAxisSize(.min).spacing($spaceSmall()),
      children: [
        Box(
          style: BoxStyler()
              .size(_dotSize, _dotSize)
              .decoration(
                BoxDecorationMix(color: kind.color(), shape: .circle),
              ),
        ),
        Flexible(
          child: StyledText(
            kind.label,
            style: TextStyler().style($labelText.mix()),
          ),
        ),
      ],
    );
  }
}
