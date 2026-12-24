import 'package:descpy_app/core/domain/device.dart';

// Android 12.
const _minApiLevel = 31;

extension CameraSupport on Device {
  /// False when the version is unknown; the sidecar checks it again.
  bool get isTooOldForCamera => switch (apiLevel) {
    final level? => level < _minApiLevel,
    null => false,
  };
}
