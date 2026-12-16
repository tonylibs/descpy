import 'package:descpy_app/features/mirror/mirror_providers.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

class OpenMirrorButton extends ConsumerWidget {
  const OpenMirrorButton({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final launch = ref.watch(mirrorLaunchProvider);
    final colors = Theme.of(context).colorScheme;
    final (text, color) = switch (launch) {
      null => ('', colors.onSurfaceVariant),
      AsyncLoading() => ('launching…', colors.onSurfaceVariant),
      AsyncError(:final error) => (errorMessage(error), colors.error),
      AsyncData() => ('launched', colors.primary),
    };

    return Row(
      children: [
        FilledButton.icon(
          onPressed: launch is AsyncLoading
              ? null
              : ref.read(mirrorLaunchProvider.notifier).launch,
          icon: const Icon(Icons.screen_share_outlined),
          label: const Text('Open mirror'),
        ),
        const SizedBox(width: 16),
        Expanded(
          child: Text(text, style: TextStyle(color: color)),
        ),
      ],
    );
  }
}
