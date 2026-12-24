import 'package:descpy_app/core/data/json_values.dart';
import 'package:descpy_app/features/camera/domain/camera_settings.dart';

extension on CameraFacing {
  String get apiValue => switch (this) {
    CameraFacing.back => 'back',
    CameraFacing.front => 'front',
  };
}

extension on CameraQuality {
  String get apiValue => switch (this) {
    CameraQuality.hd => '720p',
    CameraQuality.fhd => '1080p',
    CameraQuality.qhd => '1440p',
  };
}

CameraSettings parseCameraSettings(Object? body) {
  if (body case {
    'facing': final Object? facing,
    'quality': final Object? quality,
    'rotation': final Object? rotation,
    'microphone': final bool microphone,
  }) {
    return CameraSettings(
      facing: parseApiValue(facing, CameraFacing.values, (it) => it.apiValue),
      quality: parseApiValue(
        quality,
        CameraQuality.values,
        (it) => it.apiValue,
      ),
      rotation: parseApiValue(
        rotation,
        CameraRotation.values,
        (it) => it.degrees,
      ),
      microphone: microphone,
    );
  }
  throw const FormatException('invalid camera settings');
}

Map<String, Object?> cameraRunJson(String serial, CameraSettings settings) => {
  'serial': serial,
  'facing': settings.facing.apiValue,
  'quality': settings.quality.apiValue,
  'rotation': settings.rotation.degrees,
  'microphone': settings.microphone,
};
