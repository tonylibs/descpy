import 'package:descpy_app/core/domain/window_mode.dart';
import 'package:descpy_app/features/mirror/domain/device_display.dart';
import 'package:equatable/equatable.dart';

/// Mirror video quality preset.
enum MirrorQuality { best, balanced, low }

/// Whether the phone's physical screen stays on while mirroring.
enum PhoneScreen { on, off }

/// Typed settings for running Mirror.
class MirrorSettings extends Equatable {
  const MirrorSettings({
    this.displayId = 0,
    this.quality = MirrorQuality.balanced,
    this.audio = true,
    this.phoneScreen = PhoneScreen.on,
    this.windowMode = WindowMode.normal,
  });

  final int displayId;
  final MirrorQuality quality;
  final bool audio;
  final PhoneScreen phoneScreen;
  final WindowMode windowMode;

  /// These settings, on the main screen if the chosen one isn't in [displays].
  MirrorSettings onOneOf(List<DeviceDisplay> displays) => MirrorSettings(
    displayId: displays.any((display) => display.id == displayId)
        ? displayId
        : DeviceDisplay.main.id,
    quality: quality,
    audio: audio,
    phoneScreen: phoneScreen,
    windowMode: windowMode,
  );

  @override
  List<Object?> get props => [
    displayId,
    quality,
    audio,
    phoneScreen,
    windowMode,
  ];
}
