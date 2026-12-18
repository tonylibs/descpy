import 'package:descpy_app/core/health/health_providers.dart';
import 'package:descpy_app/core/ui/app_button.dart';
import 'package:descpy_app/core/ui/button_styles.dart';
import 'package:descpy_app/core/ui/tokens.dart';
import 'package:descpy_app/features/mirror/mirror_providers.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart' show Icons;
import 'package:mix/mix.dart';

/// Mirrors the device with this serial, and shows how the last launch went.
class MirrorButton extends ConsumerWidget {
  const MirrorButton(this.serial, {super.key});

  final String serial;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final canMirror = ref.watch(canMirrorProvider);
    final launch = ref.watch(mirrorLaunchProvider(serial));
    final (text, color) = switch (launch) {
      null => (null, $textMuted),
      AsyncLoading() => ('launching…', $textMuted),
      AsyncError(:final error) => (errorMessage(error), $danger),
      AsyncData() => ('launched', $accent),
    };

    // Wraps so that the message moves below the button in a narrow window.
    return Wrap(
      spacing: 12,
      runSpacing: 8,
      crossAxisAlignment: WrapCrossAlignment.center,
      children: [
        AppButton(
          label: 'Mirror',
          leadingIcon: Icons.screen_share_outlined,
          style: primaryButtonStyle,
          onPressed: canMirror && launch is! AsyncLoading
              ? ref.read(mirrorLaunchProvider(serial).notifier).launch
              : null,
        ),
        if (text != null)
          StyledText(
            text,
            style: TextStyler().style($bodyText.mix()).color(color()),
          ),
      ],
    );
  }
}
