import 'package:descpy_app/core/devices/device_providers.dart';
import 'package:descpy_app/core/domain/sidecar_exception.dart';
import 'package:descpy_app/core/domain/window_mode.dart';
import 'package:descpy_app/core/health/health_providers.dart';
import 'package:descpy_app/di/dependencies.dart';
import 'package:descpy_app/features/mirror/domain/device_display.dart';
import 'package:descpy_app/features/mirror/domain/mirror_settings.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

/// Saved Mirror settings from `GET /mirror/settings`. Watch only while ready.
final mirrorSettingsProvider = FutureProvider.autoDispose<MirrorSettings>((
  ref,
) async {
  try {
    return await ref.watch(mirrorRepositoryProvider).fetchMirrorSettings();
  } on SidecarException {
    if (ref.mounted) ref.read(healthMonitorProvider).check();
    rethrow;
  }
});

/// Active displays of one device. Invalidate to ask the device again.
final deviceDisplaysProvider = FutureProvider.autoDispose
    .family<List<DeviceDisplay>, String>((ref, serial) async {
      try {
        return await ref
            .watch(mirrorRepositoryProvider)
            .fetchDeviceDisplays(serial);
      } on SidecarException {
        if (ref.mounted) ref.read(healthMonitorProvider).check();
        rethrow;
      }
    });

/// Unsaved user edits for Mirror, kept while the app runs across mode switches.
@immutable
class MirrorDraft {
  const MirrorDraft({
    this.displayId,
    this.quality,
    this.audio,
    this.phoneScreen,
    this.windowMode,
  });

  final int? displayId;
  final MirrorQuality? quality;
  final bool? audio;
  final PhoneScreen? phoneScreen;
  final WindowMode? windowMode;

  MirrorSettings applyTo(MirrorSettings saved) => MirrorSettings(
    displayId: displayId ?? saved.displayId,
    quality: quality ?? saved.quality,
    audio: audio ?? saved.audio,
    phoneScreen: phoneScreen ?? saved.phoneScreen,
    windowMode: windowMode ?? saved.windowMode,
  );

  MirrorDraft copyWith({
    int? displayId,
    MirrorQuality? quality,
    bool? audio,
    PhoneScreen? phoneScreen,
    WindowMode? windowMode,
  }) => MirrorDraft(
    displayId: displayId ?? this.displayId,
    quality: quality ?? this.quality,
    audio: audio ?? this.audio,
    phoneScreen: phoneScreen ?? this.phoneScreen,
    windowMode: windowMode ?? this.windowMode,
  );
}

final mirrorDraftProvider = NotifierProvider<MirrorDraftNotifier, MirrorDraft>(
  MirrorDraftNotifier.new,
);

class MirrorDraftNotifier extends Notifier<MirrorDraft> {
  @override
  MirrorDraft build() => const MirrorDraft();

  void setDisplayId(int value) => state = state.copyWith(displayId: value);
  void setQuality(MirrorQuality value) =>
      state = state.copyWith(quality: value);
  void setAudio(bool value) => state = state.copyWith(audio: value);
  void setPhoneScreen(PhoneScreen value) =>
      state = state.copyWith(phoneScreen: value);
  void setWindowMode(WindowMode value) =>
      state = state.copyWith(windowMode: value);
}

/// Active display options and effective display id for Mirror on the target device.
@immutable
class MirrorScreenChoices {
  const MirrorScreenChoices({
    required this.displays,
    required this.selectedId,
    required this.loaded,
    required this.serial,
  });

  final List<DeviceDisplay> displays;
  final int selectedId;
  final AsyncValue<List<DeviceDisplay>>? loaded;
  final String? serial;
}

/// Effective Mirror settings (saved + unsaved edits, with display_id resolved
/// against the target device's active displays). Null until saved settings load.
final mirrorEffectiveSettingsProvider = Provider.autoDispose<MirrorSettings?>((
  ref,
) {
  final saved = switch (ref.watch(mirrorSettingsProvider)) {
    AsyncValue(hasError: true) => null,
    AsyncValue(:final value) => value,
  };
  if (saved == null) return null;
  final merged = ref.watch(mirrorDraftProvider).applyTo(saved);
  final displays = _activeDisplays(ref).displays;
  final displayId = displays.any((d) => d.id == merged.displayId)
      ? merged.displayId
      : DeviceDisplay.main.id;
  return merged.copyWith(displayId: displayId);
});

final mirrorScreenChoicesProvider = Provider.autoDispose<MirrorScreenChoices>((
  ref,
) {
  final (:displays, :loaded, :serial) = _activeDisplays(ref);
  final effective = ref.watch(mirrorEffectiveSettingsProvider);
  return MirrorScreenChoices(
    displays: displays,
    selectedId: effective?.displayId ?? DeviceDisplay.main.id,
    loaded: loaded,
    serial: serial,
  );
});

({
  List<DeviceDisplay> displays,
  AsyncValue<List<DeviceDisplay>>? loaded,
  String? serial,
})
_activeDisplays(Ref ref) {
  final serial = ref.watch(
    targetDeviceProvider.select((device) => device?.serial),
  );
  final loaded = serial == null
      ? null
      : ref.watch(deviceDisplaysProvider(serial));
  final displays = switch (loaded) {
    AsyncValue(hasError: false, :final value?) => value,
    _ => const [DeviceDisplay.main],
  };
  return (displays: displays, loaded: loaded, serial: serial);
}

/// Status of the most recent Mirror launch. Resets on mode, device, or health change.
final mirrorLaunchProvider =
    NotifierProvider.autoDispose<MirrorLaunchNotifier, AsyncValue<void>?>(
      MirrorLaunchNotifier.new,
    );

class MirrorLaunchNotifier extends Notifier<AsyncValue<void>?> {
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
    final settings = ref.read(mirrorEffectiveSettingsProvider);
    if (device == null || settings == null) return;
    state = const AsyncLoading();
    final result = await AsyncValue.guard(
      () => ref
          .read(mirrorRepositoryProvider)
          .runMirror(serial: device.serial, settings: settings),
    );
    if (!ref.mounted) return;
    state = result;
    if (result.hasError) ref.read(healthMonitorProvider).check();
  }
}
