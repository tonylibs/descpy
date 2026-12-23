import 'package:descpy_app/core/domain/sidecar_exception.dart';
import 'package:descpy_app/core/ui/app_button.dart';
import 'package:descpy_app/core/ui/button_styles.dart';
import 'package:descpy_app/core/ui/tokens.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_riverpod/misc.dart' show ProviderException;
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
  final AsyncValue<void>? launch;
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
    final onPressed = canRun && launch is! AsyncLoading ? onRun : null;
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
        if (canRetry && launch is AsyncError)
          AppButton(
            label: 'Retry',
            style: outlinedButtonStyle($accent),
            onPressed: onPressed,
          ),
      ],
    );
  }

  Widget _result(AsyncValue<void> launch) {
    final (text, color) = switch (launch) {
      AsyncLoading() => (progressText, $textMuted),
      AsyncError(:final error) => (launchErrorMessage(error), $danger),
      AsyncData() => (successText ?? '$featureName was launched.', $accent),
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

/// Converts a launch failure into a user-facing message.
String launchErrorMessage(Object error) => switch (error) {
  SidecarException(:final message) => message,
  // Riverpod wraps errors from other providers, with a full stack trace.
  ProviderException(:final exception) => launchErrorMessage(exception),
  _ => 'unexpected error: $error',
};
