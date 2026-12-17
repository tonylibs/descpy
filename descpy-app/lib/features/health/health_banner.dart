import 'package:descpy_app/core/api/health_report.dart';
import 'package:descpy_app/features/health/retry_button.dart';
import 'package:descpy_app/features/health/status_colors.dart';
import 'package:material_ui/material_ui.dart';

class HealthBanner extends StatelessWidget {
  const HealthBanner(this.problem, {super.key});

  static const _messageWidth = 480.0;

  final Unhealthy problem;

  @override
  Widget build(BuildContext context) {
    final colors = StatusColors.of(context);
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: colors.issueContainer,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: colors.issue),
      ),
      // Wraps so that Retry moves below the message in a narrow window.
      child: Wrap(
        alignment: WrapAlignment.spaceBetween,
        crossAxisAlignment: WrapCrossAlignment.center,
        spacing: 16,
        runSpacing: 12,
        children: [
          ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: _messageWidth),
            child: _message(context, colors),
          ),
          RetryButton(color: colors.onIssueContainer),
        ],
      ),
    );
  }

  Widget _message(BuildContext context, StatusColors colors) {
    final textTheme = Theme.of(context).textTheme.apply(
      bodyColor: colors.onIssueContainer,
      displayColor: colors.onIssueContainer,
    );
    return Row(
      mainAxisSize: MainAxisSize.min,
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Icon(Icons.warning_amber_rounded, color: colors.issue),
        const SizedBox(width: 12),
        Flexible(
          // Read out as one message when the banner appears.
          child: MergeSemantics(
            child: Semantics(
              liveRegion: true,
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text("Can't mirror devices", style: textTheme.titleMedium),
                  const SizedBox(height: 4),
                  Text(problem.reason, style: textTheme.bodyMedium),
                  Text(problem.hint, style: textTheme.bodyMedium),
                ],
              ),
            ),
          ),
        ),
      ],
    );
  }
}
