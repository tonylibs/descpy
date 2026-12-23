import 'package:descpy_app/core/devices/device_providers.dart';
import 'package:descpy_app/core/domain/sidecar_exception.dart';
import 'package:descpy_app/core/domain/window_mode.dart';
import 'package:descpy_app/core/health/health_providers.dart';
import 'package:descpy_app/di/dependencies.dart';
import 'package:descpy_app/features/dex/domain/dex_settings.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

/// Saved Dex settings from `GET /dex/settings`. Watch only while ready.
final dexSettingsProvider = FutureProvider.autoDispose<DexSettings>((
  ref,
) async {
  try {
    return await ref.watch(dexRepositoryProvider).fetchDexSettings();
  } on SidecarException {
    if (ref.mounted) ref.read(healthMonitorProvider).check();
    rethrow;
  }
});

/// Unsaved user edits for Dex, kept while the app runs across mode switches.
@immutable
class DexDraft {
  const DexDraft({this.resolution, this.onClose, this.audio, this.windowMode});

  final DexResolution? resolution;
  final DexOnClose? onClose;
  final bool? audio;
  final WindowMode? windowMode;

  DexSettings applyTo(DexSettings saved) => DexSettings(
    resolution: resolution ?? saved.resolution,
    onClose: onClose ?? saved.onClose,
    audio: audio ?? saved.audio,
    windowMode: windowMode ?? saved.windowMode,
  );

  DexDraft copyWith({
    DexResolution? resolution,
    DexOnClose? onClose,
    bool? audio,
    WindowMode? windowMode,
  }) => DexDraft(
    resolution: resolution ?? this.resolution,
    onClose: onClose ?? this.onClose,
    audio: audio ?? this.audio,
    windowMode: windowMode ?? this.windowMode,
  );
}

final dexDraftProvider = NotifierProvider<DexDraftNotifier, DexDraft>(
  DexDraftNotifier.new,
);

class DexDraftNotifier extends Notifier<DexDraft> {
  @override
  DexDraft build() => const DexDraft();

  void setResolution(DexResolution value) =>
      state = state.copyWith(resolution: value);
  void setOnClose(DexOnClose value) => state = state.copyWith(onClose: value);
  void setAudio(bool value) => state = state.copyWith(audio: value);
  void setWindowMode(WindowMode value) =>
      state = state.copyWith(windowMode: value);
}

/// Effective Dex settings (saved + unsaved edits). Null until saved settings load.
final dexEffectiveSettingsProvider = Provider.autoDispose<DexSettings?>((ref) {
  final saved = switch (ref.watch(dexSettingsProvider)) {
    AsyncValue(hasError: true) => null,
    AsyncValue(:final value) => value,
  };
  if (saved == null) return null;
  return ref.watch(dexDraftProvider).applyTo(saved);
});

/// Status of the most recent Dex launch. Resets on mode, device, or health change.
final dexLaunchProvider =
    NotifierProvider.autoDispose<DexLaunchNotifier, AsyncValue<void>?>(
      DexLaunchNotifier.new,
    );

class DexLaunchNotifier extends Notifier<AsyncValue<void>?> {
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
    final settings = ref.read(dexEffectiveSettingsProvider);
    if (device == null || settings == null) return;
    state = const AsyncLoading();
    final result = await AsyncValue.guard(
      () => ref
          .read(dexRepositoryProvider)
          .runDex(serial: device.serial, settings: settings),
    );
    if (!ref.mounted) return;
    state = result;
    if (result.hasError) ref.read(healthMonitorProvider).check();
  }
}
