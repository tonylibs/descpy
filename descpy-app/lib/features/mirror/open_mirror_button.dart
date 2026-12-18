import 'package:descpy_app/core/health/health_providers.dart';
import 'package:descpy_app/core/ui/app_button.dart';
import 'package:descpy_app/core/ui/button_styles.dart';
import 'package:descpy_app/core/ui/tokens.dart';
import 'package:descpy_app/features/mirror/mirror_providers.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart' show Icons;
import 'package:mix/mix.dart';

class OpenMirrorButton extends ConsumerWidget {
  const OpenMirrorButton({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final canMirror = ref.watch(canMirrorProvider);
    final launch = ref.watch(mirrorLaunchProvider);
    final (text, color) = switch (launch) {
      null => ('', $textMuted),
      AsyncLoading() => ('launching…', $textMuted),
      AsyncError(:final error) => (errorMessage(error), $danger),
      AsyncData() => ('launched', $accent),
    };

    // Wraps so that the message moves below the button in a narrow window.
    return Wrap(
      spacing: 16,
      runSpacing: 8,
      crossAxisAlignment: WrapCrossAlignment.center,
      children: [
        AppButton(
          label: 'Open mirror',
          leadingIcon: Icons.screen_share_outlined,
          style: primaryButtonStyle,
          onPressed: canMirror && launch is! AsyncLoading
              ? ref.read(mirrorLaunchProvider.notifier).launch
              : null,
        ),
        StyledText(
          text,
          style: TextStyler().style($bodyText.mix()).color(color()),
        ),
      ],
    );
  }
}
