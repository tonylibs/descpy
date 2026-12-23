import 'package:descpy_app/core/devices/device_providers.dart';
import 'package:descpy_app/core/domain/sidecar_exception.dart';
import 'package:descpy_app/core/health/health_providers.dart';
import 'package:descpy_app/di/dependencies.dart';
import 'package:descpy_app/features/camera/domain/camera_settings.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

/// Saved Camera settings from `GET /camera/settings`. Watch only while ready.
final cameraSettingsProvider = FutureProvider.autoDispose<CameraSettings>((
  ref,
) async {
  try {
    return await ref.watch(cameraRepositoryProvider).fetchCameraSettings();
  } on SidecarException {
    if (ref.mounted) ref.read(healthMonitorProvider).check();
    rethrow;
  }
});

/// Unsaved user edits for Camera, kept while the app runs across mode switches.
@immutable
class CameraDraft {
  const CameraDraft({
    this.facing,
    this.quality,
    this.rotation,
    this.microphone,
  });

  final CameraFacing? facing;
  final CameraQuality? quality;
  final CameraRotation? rotation;
  final bool? microphone;

  CameraSettings applyTo(CameraSettings saved) => CameraSettings(
    facing: facing ?? saved.facing,
    quality: quality ?? saved.quality,
    rotation: rotation ?? saved.rotation,
    microphone: microphone ?? saved.microphone,
  );

  CameraDraft copyWith({
    CameraFacing? facing,
    CameraQuality? quality,
    CameraRotation? rotation,
    bool? microphone,
  }) => CameraDraft(
    facing: facing ?? this.facing,
    quality: quality ?? this.quality,
    rotation: rotation ?? this.rotation,
    microphone: microphone ?? this.microphone,
  );
}

final cameraDraftProvider = NotifierProvider<CameraDraftNotifier, CameraDraft>(
  CameraDraftNotifier.new,
);

class CameraDraftNotifier extends Notifier<CameraDraft> {
  @override
  CameraDraft build() => const CameraDraft();

  void setFacing(CameraFacing value) => state = state.copyWith(facing: value);
  void setQuality(CameraQuality value) =>
      state = state.copyWith(quality: value);
  void setRotation(CameraRotation value) =>
      state = state.copyWith(rotation: value);
  void setMicrophone(bool value) => state = state.copyWith(microphone: value);
}

/// Effective Camera settings (saved + unsaved edits). Null until saved ones load.
final cameraEffectiveSettingsProvider = Provider.autoDispose<CameraSettings?>((
  ref,
) {
  final saved = switch (ref.watch(cameraSettingsProvider)) {
    AsyncValue(hasError: true) => null,
    AsyncValue(:final value) => value,
  };
  if (saved == null) return null;
  return ref.watch(cameraDraftProvider).applyTo(saved);
});

/// Why the target device can't open a camera, or null when it may be able to.
/// Watch only while ready.
final cameraUnavailableReasonProvider = Provider.autoDispose<String?>((ref) {
  final device = ref.watch(targetDeviceProvider);
  if (device == null || !device.isTooOldForCamera) return null;
  const needed = 'Needs Android 12 or later.';
  final version = device.androidVersion;
  return version == null ? needed : '$needed This phone has Android $version.';
});

/// Status of the most recent opening. Resets on mode, device, or health change.
final cameraLaunchProvider =
    NotifierProvider.autoDispose<CameraLaunchNotifier, AsyncValue<void>?>(
      CameraLaunchNotifier.new,
    );

class CameraLaunchNotifier extends Notifier<AsyncValue<void>?> {
  @override
  AsyncValue<void>? build() {
    if (ref.watch(canMirrorProvider)) {
      ref.watch(targetDeviceProvider.select((device) => device?.serial));
    }
    return null;
  }

  Future<void> launch() async {
    // Capture ref before `await`: Riverpod reuses the notifier across rebuilds.
    final ref = this.ref;
    final device = ref.read(targetDeviceProvider);
    final settings = ref.read(cameraEffectiveSettingsProvider);
    if (device == null || settings == null) return;
    state = const AsyncLoading();
    final result = await AsyncValue.guard(
      () => ref
          .read(cameraRepositoryProvider)
          .runCamera(serial: device.serial, settings: settings),
    );
    if (!ref.mounted) return;
    state = result;
    if (result.hasError) ref.read(healthMonitorProvider).check();
  }
}
