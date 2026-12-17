/// An attached Android device, as the sidecar reports it.
class Device {
  const Device({required this.name, required this.serial, required this.state});

  final String name;
  final String serial;
  final DeviceState state;

  bool get isReady => state == DeviceState.ready;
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
