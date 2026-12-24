import 'package:descpy_app/core/domain/health_report.dart';
import 'package:descpy_app/core/ui/tokens.dart';
import 'package:descpy_app/features/health/presentation/retry_button.dart';
import 'package:flutter/widgets.dart';
import 'package:material_ui/material_ui.dart' show Icons;
import 'package:mix/mix.dart';

class HealthBanner extends StatelessWidget {
  const HealthBanner(this.problem, {super.key});

  static const _messageWidth = 480.0;

  static final _boxStyle = BoxStyler()
      .width(double.infinity)
      .padding(.all($spaceMedium()))
      .color($issueContainer())
      .borderRadius(.circular(12))
      .border(.all(.color($issue())));
  static final _iconStyle = IconStyler().color($issue());
  static final _titleStyle = TextStyler()
      .style($titleText.mix())
      .color($onIssueContainer());
  static final _bodyStyle = TextStyler()
      .style($bodyText.mix())
      .color($onIssueContainer());

  final Unhealthy problem;

  @override
  Widget build(BuildContext context) {
    return Box(
      style: _boxStyle,
      // Wraps so that Retry moves below the message in a narrow window.
      child: Wrap(
        alignment: WrapAlignment.spaceBetween,
        crossAxisAlignment: WrapCrossAlignment.center,
        spacing: 16,
        runSpacing: 12,
        children: [
          ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: _messageWidth),
            child: _message(),
          ),
          const RetryButton(foreground: $onIssueContainer),
        ],
      ),
    );
  }

  Widget _message() {
    return Row(
      mainAxisSize: MainAxisSize.min,
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        StyledIcon(icon: Icons.warning_amber_rounded, style: _iconStyle),
        const SizedBox(width: 12),
        Flexible(
          // Read out as one message when the banner appears.
          child: MergeSemantics(
            child: Semantics(
              liveRegion: true,
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  StyledText("Can't mirror devices", style: _titleStyle),
                  const SizedBox(height: 4),
                  StyledText(problem.reason, style: _bodyStyle),
                  StyledText(problem.hint, style: _bodyStyle),
                ],
              ),
            ),
          ),
        ),
      ],
    );
  }
}
