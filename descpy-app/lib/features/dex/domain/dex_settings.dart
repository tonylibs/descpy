import 'package:descpy_app/core/domain/window_mode.dart';
import 'package:equatable/equatable.dart';

/// Dex virtual display resolution preset.
enum DexResolution { hd, fhd, qhd }

/// What happens to apps running on the Dex virtual display when the window closes.
enum DexOnClose { move, close }

/// Typed settings for running Dex.
class DexSettings extends Equatable {
  const DexSettings({
    this.resolution = DexResolution.fhd,
    this.onClose = DexOnClose.move,
    this.audio = true,
    this.windowMode = WindowMode.normal,
  });

  final DexResolution resolution;
  final DexOnClose onClose;
  final bool audio;
  final WindowMode windowMode;

  @override
  List<Object?> get props => [resolution, onClose, audio, windowMode];
}
