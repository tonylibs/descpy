import 'package:descpy_app/core/domain/window_mode.dart';
import 'package:descpy_app/features/mirror/domain/mirror_settings.dart';
import 'package:equatable/equatable.dart';

/// What the user changed in the Mirror settings and hasn't run yet. Null means unchanged.
class MirrorDraft extends Equatable {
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

  /// Both edits, of which [newer] wins.
  MirrorDraft merge(MirrorDraft newer) => MirrorDraft(
    displayId: newer.displayId ?? displayId,
    quality: newer.quality ?? quality,
    audio: newer.audio ?? audio,
    phoneScreen: newer.phoneScreen ?? phoneScreen,
    windowMode: newer.windowMode ?? windowMode,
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
