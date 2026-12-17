import 'package:descpy_app/core/health/health_providers.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

/// Runs the health check again; disabled while a check is running.
class RetryButton extends ConsumerWidget {
  const RetryButton({super.key, this.color});

  final Color? color;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final isChecking = ref.watch(healthProvider).isLoading;
    return OutlinedButton(
      style: OutlinedButton.styleFrom(foregroundColor: color),
      onPressed: isChecking ? null : () => ref.invalidate(healthProvider),
      child: const Text('Retry'),
    );
  }
}
