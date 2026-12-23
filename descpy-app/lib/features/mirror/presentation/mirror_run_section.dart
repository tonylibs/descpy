import 'package:descpy_app/core/devices/device_providers.dart';
import 'package:descpy_app/core/health/health_providers.dart';
import 'package:descpy_app/core/ui/launch_bar.dart';
import 'package:descpy_app/features/mirror/mirror_providers.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

/// Run action and launch feedback for Mirror.
class MirrorRunSection extends ConsumerWidget {
  const MirrorRunSection({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final (:canRun, :text) = _readiness(ref);
    final launch = ref.watch(mirrorLaunchProvider);
    return LaunchBar(
      featureName: 'Mirror',
      canRun: canRun,
      statusText: text,
      launch: launch,
      onRun: ref.read(mirrorLaunchProvider.notifier).launch,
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
    if (ref.watch(mirrorEffectiveSettingsProvider) == null) {
      return (canRun: false, text: null);
    }
    return (canRun: true, text: 'Mirror on ${device.name}');
  }
}
