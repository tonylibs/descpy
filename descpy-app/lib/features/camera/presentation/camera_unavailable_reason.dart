import 'package:descpy_app/core/domain/device.dart';
import 'package:descpy_app/core/presentation/android_needed.dart';
import 'package:descpy_app/features/camera/domain/camera_support.dart';

/// Why [device] can't open a camera, for the user. Null when it may be able to,
/// or when there is no device.
String? cameraUnavailableReason(Device? device) {
  if (device == null || !device.isTooOldForCamera) return null;
  return androidNeeded(device, '12');
}
