import 'package:descpy_app/core/domain/window_mode.dart';
import 'package:descpy_app/features/dex/domain/dex_settings.dart';
import 'package:equatable/equatable.dart';

/// What the user changed in the Dex settings and hasn't run yet. Null means unchanged.
class DexDraft extends Equatable {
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

  /// Both edits, of which [newer] wins.
  DexDraft merge(DexDraft newer) => DexDraft(
    resolution: newer.resolution ?? resolution,
    onClose: newer.onClose ?? onClose,
    audio: newer.audio ?? audio,
    windowMode: newer.windowMode ?? windowMode,
  );

  @override
  List<Object?> get props => [resolution, onClose, audio, windowMode];
}
