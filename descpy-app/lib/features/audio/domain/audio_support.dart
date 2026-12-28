import 'package:descpy_app/core/domain/device.dart';

// Android 11.
const _minApiLevel = 30;

extension AudioSupport on Device {
  /// False when the version is unknown; the sidecar checks it again.
  bool get isTooOldForAudio => switch (apiLevel) {
    final level? => level < _minApiLevel,
    null => false,
  };
}
