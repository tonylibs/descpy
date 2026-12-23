import 'package:descpy_app/features/camera/domain/camera_settings.dart';

extension CameraFacingLabel on CameraFacing {
  String get label => switch (this) {
    CameraFacing.back => 'Back',
    CameraFacing.front => 'Front',
  };
}

extension CameraQualityLabel on CameraQuality {
  String get label => switch (this) {
    CameraQuality.hd => '720p',
    CameraQuality.fhd => '1080p',
    CameraQuality.qhd => '1440p',
  };
}

extension CameraRotationLabel on CameraRotation {
  String get label => '$degrees°';
}
