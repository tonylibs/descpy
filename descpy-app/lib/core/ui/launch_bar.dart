import 'package:descpy_app/core/presentation/launch_status.dart';
import 'package:descpy_app/core/ui/app_button.dart';
import 'package:descpy_app/core/ui/button_styles.dart';
import 'package:descpy_app/core/ui/tokens.dart';
import 'package:flutter/widgets.dart';
import 'package:material_ui/material_ui.dart' show Icons;
import 'package:mix/mix.dart';

/// Shared launch button, target/disabled explanation, and live-region launch status.
class LaunchBar extends StatelessWidget {
  const LaunchBar({
    required this.featureName,
    required this.canRun,
    required this.statusText,
    required this.launch,
    required this.onRun,
    this.actionText = 'Run',
    this.progressText = 'Launching…',
    this.successText,
    this.canRetry = false,
    super.key,
  });

  final String featureName;
  final bool canRun;

  /// Target device text (when ready) or disabled explanation (when not).
  final String? statusText;

  /// State of the most recent launch, or null before launching / after reset.
  final LaunchStatus? launch;
  final VoidCallback onRun;

  /// The label of the button.
  final String actionText;
  final String progressText;

  /// Shown after a launch. Without it, says that the feature was launched.
  final String? successText;

  /// Whether to show a Retry button after a failed launch.
  final bool canRetry;

  @override
  Widget build(BuildContext context) {
    final launch = this.launch;
    final statusText = this.statusText;
    final onPressed = canRun && launch is! LaunchRunning ? onRun : null;
    // Wraps so that the texts move below the button in a narrow window.
    return Wrap(
      spacing: 16,
      runSpacing: 8,
      crossAxisAlignment: WrapCrossAlignment.center,
      children: [
        AppButton(
          label: actionText,
          leadingIcon: Icons.play_arrow,
          style: primaryButtonStyle,
          onPressed: onPressed,
        ),
        if (statusText != null)
          StyledText(statusText, style: TextStyler().style($bodyText.mix())),
        if (launch != null) _result(launch),
        if (canRetry && launch is LaunchFailed)
          AppButton(
            label: 'Retry',
            style: outlinedButtonStyle($accent),
            onPressed: onPressed,
          ),
      ],
    );
  }

  Widget _result(LaunchStatus launch) {
    final (text, color) = switch (launch) {
      LaunchRunning() => (progressText, $textMuted),
      LaunchFailed(:final message) => (message, $danger),
      LaunchSucceeded() => (
        successText ?? '$featureName was launched.',
        $accent,
      ),
    };
    return Semantics(
      liveRegion: true,
      child: StyledText(
        text,
        style: TextStyler().style($bodyText.mix()).color(color()),
      ),
    );
  }
}
