import 'package:descpy_app/core/devices/device_providers.dart';
import 'package:descpy_app/core/health/health_providers.dart';
import 'package:descpy_app/core/ui/launch_bar.dart';
import 'package:descpy_app/features/dex/dex_providers.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

/// Run action and launch feedback for Dex.
class DexRunSection extends ConsumerWidget {
  const DexRunSection({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final (:canRun, :text) = _readiness(ref);
    final launch = ref.watch(dexLaunchProvider);
    return LaunchBar(
      featureName: 'Dex',
      canRun: canRun,
      statusText: text,
      launch: launch,
      onRun: ref.read(dexLaunchProvider.notifier).launch,
    );
  }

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
    if (ref.watch(dexEffectiveSettingsProvider) == null) {
      return (canRun: false, text: null);
    }
    return (canRun: true, text: 'Dex on ${device.name}');
  }
}
