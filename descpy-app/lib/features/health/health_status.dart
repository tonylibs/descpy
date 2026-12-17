import 'package:descpy_app/features/health/status_colors.dart';
import 'package:material_ui/material_ui.dart';

enum HealthStatusKind {
  checking('Checking…'),
  ready('Ready'),
  issue('Issue');

  const HealthStatusKind(this.label);

  final String label;
}

/// The readiness shown next to the app name. The text alone carries the meaning.
class HealthStatus extends StatelessWidget {
  const HealthStatus(this.kind, {super.key});

  static const _dotSize = 10.0;

  final HealthStatusKind kind;

  @override
  Widget build(BuildContext context) {
    final colors = StatusColors.of(context);
    final dotColor = switch (kind) {
      HealthStatusKind.checking => Theme.of(context).colorScheme.outline,
      HealthStatusKind.ready => colors.ready,
      HealthStatusKind.issue => colors.issue,
    };
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        Container(
          width: _dotSize,
          height: _dotSize,
          decoration: BoxDecoration(color: dotColor, shape: BoxShape.circle),
        ),
        const SizedBox(width: 8),
        Flexible(
          child: Text(
            kind.label,
            style: Theme.of(context).textTheme.labelLarge,
          ),
        ),
      ],
    );
  }
}
