import 'package:descpy_app/core/devices/device_providers.dart';
import 'package:descpy_app/core/health/health_providers.dart';
import 'package:descpy_app/core/ui/launch_bar.dart';
import 'package:descpy_app/features/camera/camera_providers.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

/// The action that opens the camera, and what came of it.
class CameraRunSection extends ConsumerWidget {
  const CameraRunSection({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final (:canRun, :text) = _readiness(ref);
    return LaunchBar(
      featureName: 'Camera',
      actionText: 'Open camera',
      progressText: 'Opening camera…',
      successText: 'Camera was opened.',
      canRetry: true,
      canRun: canRun,
      statusText: text,
      launch: ref.watch(cameraLaunchProvider),
      onRun: ref.read(cameraLaunchProvider.notifier).launch,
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
    if (ref.watch(cameraUnavailableReasonProvider) case final reason?) {
      return (canRun: false, text: reason);
    }
    if (ref.watch(cameraEffectiveSettingsProvider) == null) {
      return (canRun: false, text: null);
    }
    return (canRun: true, text: 'Camera on ${device.name}');
  }
}
