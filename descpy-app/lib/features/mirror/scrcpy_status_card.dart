import 'package:descpy_app/features/mirror/mirror_providers.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

class ScrcpyStatusCard extends ConsumerWidget {
  const ScrcpyStatusCard({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final version = ref.watch(scrcpyVersionProvider);
    final colors = Theme.of(context).colorScheme;
    final (icon, color, text) = switch (version) {
      AsyncValue(isLoading: true) => (
        Icons.hourglass_empty,
        colors.onSurfaceVariant,
        'checking…',
      ),
      AsyncError(:final error) => (
        Icons.error_outline,
        colors.error,
        errorMessage(error),
      ),
      AsyncValue(:final value) => (
        Icons.check_circle_outline,
        colors.primary,
        'scrcpy $value',
      ),
    };

    return Card.filled(
      margin: EdgeInsets.zero,
      child: Padding(
        padding: const EdgeInsets.fromLTRB(20, 16, 8, 16),
        child: Row(
          children: [
            Icon(icon, color: color),
            const SizedBox(width: 16),
            Expanded(
              child: Text(text, style: Theme.of(context).textTheme.titleMedium),
            ),
            IconButton(
              tooltip: 'Check again',
              onPressed: version.isLoading
                  ? null
                  : () => ref.invalidate(scrcpyVersionProvider),
              icon: const Icon(Icons.refresh),
            ),
          ],
        ),
      ),
    );
  }
}
