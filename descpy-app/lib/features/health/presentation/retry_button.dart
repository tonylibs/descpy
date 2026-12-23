import 'package:descpy_app/core/health/health_providers.dart';
import 'package:descpy_app/core/ui/app_button.dart';
import 'package:descpy_app/core/ui/button_styles.dart';
import 'package:descpy_app/core/ui/tokens.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:mix/mix.dart';

/// Runs the health check again; disabled while a check is running.
class RetryButton extends ConsumerWidget {
  const RetryButton({super.key, this.foreground = $accent, this.beforeCheck});

  final ColorToken foreground;

  /// Called first when the button is pressed.
  final VoidCallback? beforeCheck;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final isChecking = ref.watch(healthProvider).isLoading;
    return AppButton(
      label: 'Retry',
      style: outlinedButtonStyle(foreground),
      onPressed: isChecking
          ? null
          : () {
              beforeCheck?.call();
              ref.invalidate(healthProvider);
            },
    );
  }
}
