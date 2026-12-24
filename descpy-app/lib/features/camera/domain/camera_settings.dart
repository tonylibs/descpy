import 'package:equatable/equatable.dart';

enum CameraFacing { back, front }

/// The largest widescreen picture to ask for. A camera may only have smaller ones.
enum CameraQuality { hd, fhd, qhd }

/// How far to turn the picture clockwise.
enum CameraRotation {
  none(0),
  clockwise(90),
  halfTurn(180),
  counterclockwise(270);

  const CameraRotation(this.degrees);

  final int degrees;
}

/// Typed settings for opening a camera of the phone.
class CameraSettings extends Equatable {
  const CameraSettings({
    this.facing = CameraFacing.back,
    this.quality = CameraQuality.fhd,
    this.rotation = CameraRotation.none,
    this.microphone = false,
  });

  final CameraFacing facing;
  final CameraQuality quality;
  final CameraRotation rotation;
  final bool microphone;

  @override
  List<Object?> get props => [facing, quality, rotation, microphone];
}
