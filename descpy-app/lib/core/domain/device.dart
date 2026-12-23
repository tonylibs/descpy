import 'package:equatable/equatable.dart';

/// An attached Android device, as the sidecar reports it.
class Device extends Equatable {
  const Device({
    required this.name,
    required this.serial,
    required this.state,
    this.androidVersion,
    this.apiLevel,
  });

  // Android 12.
  static const _minCameraApiLevel = 31;

  final String name;
  final String serial;
  final DeviceState state;

  /// The Android version for display, such as "14". Null when unknown.
  final String? androidVersion;

  /// The Android version to compare. Null when unknown.
  final int? apiLevel;

  bool get isReady => state == DeviceState.ready;

  /// False when the version is unknown; the sidecar checks it again.
  bool get isTooOldForCamera => switch (apiLevel) {
    final level? => level < _minCameraApiLevel,
    null => false,
  };

  @override
  List<Object?> get props => [name, serial, state, androidVersion, apiLevel];
}

/// The names match the sidecar's `state` values.
enum DeviceState {
  /// Can be mirrored.
  ready,

  /// The user still has to allow USB debugging on the device.
  unauthorized,

  /// Known, but not usable.
  offline,
}
