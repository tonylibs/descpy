import 'package:flutter/foundation.dart';

enum CameraFacing {
  back('back', 'Back'),
  front('front', 'Front');

  const CameraFacing(this.apiValue, this.label);

  final String apiValue;
  final String label;

  static CameraFacing parse(Object? raw) {
    for (final facing in values) {
      if (facing.apiValue == raw) return facing;
    }
    throw FormatException('unknown camera facing: $raw');
  }
}

/// The largest widescreen picture to ask for. A camera may only have smaller ones.
enum CameraQuality {
  hd('720p'),
  fhd('1080p'),
  qhd('1440p');

  const CameraQuality(this.apiValue);

  final String apiValue;

  String get label => apiValue;

  static CameraQuality parse(Object? raw) {
    for (final quality in values) {
      if (quality.apiValue == raw) return quality;
    }
    throw FormatException('unknown camera quality: $raw');
  }
}

/// How far to turn the picture clockwise.
enum CameraRotation {
  none(0),
  clockwise(90),
  halfTurn(180),
  counterclockwise(270);

  const CameraRotation(this.degrees);

  final int degrees;

  String get label => '$degrees°';

  static CameraRotation parse(Object? raw) {
    for (final rotation in values) {
      if (rotation.degrees == raw) return rotation;
    }
    throw FormatException('unknown camera rotation: $raw');
  }
}

/// Typed settings for opening a camera of the phone.
@immutable
class CameraSettings {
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

  factory CameraSettings.fromJson(Object? body) {
    if (body case {
      'facing': final Object? facing,
      'quality': final Object? quality,
      'rotation': final Object? rotation,
      'microphone': final bool microphone,
    }) {
      return CameraSettings(
        facing: CameraFacing.parse(facing),
        quality: CameraQuality.parse(quality),
        rotation: CameraRotation.parse(rotation),
        microphone: microphone,
      );
    }
    throw const FormatException('invalid camera settings');
  }

  Map<String, Object?> toRunJson(String serial) => {
    'serial': serial,
    'facing': facing.apiValue,
    'quality': quality.apiValue,
    'rotation': rotation.degrees,
    'microphone': microphone,
  };

  @override
  bool operator ==(Object other) =>
      other is CameraSettings &&
      other.facing == facing &&
      other.quality == quality &&
      other.rotation == rotation &&
      other.microphone == microphone;

  @override
  int get hashCode => Object.hash(facing, quality, rotation, microphone);
}
