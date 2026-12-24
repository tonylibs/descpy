import 'package:descpy_app/features/camera/domain/camera_settings.dart';
import 'package:equatable/equatable.dart';

/// What the user changed in the Camera settings and hasn't run yet. Null means unchanged.
class CameraDraft extends Equatable {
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

  /// Both edits, of which [newer] wins.
  CameraDraft merge(CameraDraft newer) => CameraDraft(
    facing: newer.facing ?? facing,
    quality: newer.quality ?? quality,
    rotation: newer.rotation ?? rotation,
    microphone: newer.microphone ?? microphone,
  );

  @override
  List<Object?> get props => [facing, quality, rotation, microphone];
}
