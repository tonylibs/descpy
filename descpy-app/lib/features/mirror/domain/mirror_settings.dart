import 'package:descpy_app/core/domain/window_mode.dart';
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

  MirrorSettings copyWith({
    int? displayId,
    MirrorQuality? quality,
    bool? audio,
    PhoneScreen? phoneScreen,
    WindowMode? windowMode,
  }) => MirrorSettings(
    displayId: displayId ?? this.displayId,
    quality: quality ?? this.quality,
    audio: audio ?? this.audio,
    phoneScreen: phoneScreen ?? this.phoneScreen,
    windowMode: windowMode ?? this.windowMode,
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
