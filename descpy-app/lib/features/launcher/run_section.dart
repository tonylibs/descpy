import 'package:descpy_app/core/devices/device_providers.dart';
import 'package:descpy_app/core/health/health_providers.dart';
import 'package:descpy_app/core/ui/app_button.dart';
import 'package:descpy_app/core/ui/button_styles.dart';
import 'package:descpy_app/core/ui/tokens.dart';
import 'package:descpy_app/features/launcher/feature_providers.dart';
import 'package:descpy_app/features/launcher/launch_provider.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart' show Icons;
import 'package:mix/mix.dart';

/// Runs the chosen feature. Says on which device, or why it can't, and how the
/// last launch went.
class RunSection extends ConsumerWidget {
  const RunSection({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final (:canRun, :text) = _readiness(ref);
    final launch = ref.watch(launchProvider);

    // Wraps so that the texts move below the button in a narrow window.
    return Wrap(
      spacing: 16,
      runSpacing: 8,
      crossAxisAlignment: WrapCrossAlignment.center,
      children: [
        AppButton(
          label: 'Run',
          leadingIcon: Icons.play_arrow,
          style: primaryButtonStyle,
          onPressed: canRun && launch is! AsyncLoading
              ? ref.read(launchProvider.notifier).launch
              : null,
        ),
        if (text != null)
          StyledText(text, style: TextStyler().style($bodyText.mix())),
        if (launch != null) _result(ref, launch),
      ],
    );
  }

  /// Whether the button works, and what will run where or why it doesn't work.
  ({bool canRun, String? text}) _readiness(WidgetRef ref) {
    if (!ref.watch(canMirrorProvider)) {
      return (canRun: false, text: 'descpy has to be ready first.');
    }
    final device = ref.watch(targetDeviceProvider);
    if (device == null) {
      final hasReadyDevice = ref.watch(readyDevicesProvider).isNotEmpty;
      return (
        canRun: false,
        text: hasReadyDevice
            ? 'Select a device to run on.'
            : 'A ready device is needed.',
      );
    }
    final feature = ref.watch(chosenFeatureProvider);
    // The features section says what is wrong.
    if (feature == null) return (canRun: false, text: null);
    return (canRun: true, text: '${feature.name} on ${device.name}');
  }

  Widget _result(WidgetRef ref, AsyncValue<void> launch) {
    final name = ref.watch(chosenFeatureProvider)?.name;
    final (text, color) = switch (launch) {
      AsyncLoading() => ('Launching…', $textMuted),
      AsyncError(:final error) => (errorMessage(error), $danger),
      AsyncData() => ('$name was launched.', $accent),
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
