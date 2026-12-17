import 'package:descpy_app/core/health/health_providers.dart';
import 'package:descpy_app/features/mirror/mirror_providers.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

/// Mirrors the device with this serial, and shows how the last launch went.
class MirrorButton extends ConsumerWidget {
  const MirrorButton(this.serial, {super.key});

  final String serial;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final canMirror = ref.watch(canMirrorProvider);
    final launch = ref.watch(mirrorLaunchProvider(serial));
    final colors = Theme.of(context).colorScheme;
    final (text, color) = switch (launch) {
      null => (null, colors.onSurfaceVariant),
      AsyncLoading() => ('launching…', colors.onSurfaceVariant),
      AsyncError(:final error) => (errorMessage(error), colors.error),
      AsyncData() => ('launched', colors.primary),
    };

    // Wraps so that the message moves below the button in a narrow window.
    return Wrap(
      spacing: 12,
      runSpacing: 8,
      crossAxisAlignment: WrapCrossAlignment.center,
      children: [
        FilledButton.icon(
          onPressed: canMirror && launch is! AsyncLoading
              ? ref.read(mirrorLaunchProvider(serial).notifier).launch
              : null,
          icon: const Icon(Icons.screen_share_outlined),
          label: const Text('Mirror'),
        ),
        if (text != null) Text(text, style: TextStyle(color: color)),
      ],
    );
  }
}
