part of 'devices_bloc.dart';

sealed class DevicesEvent {
  const DevicesEvent();
}

/// Follows the devices from now on, whenever descpy is healthy. Sent once, when the
/// bloc is created.
class DevicesStarted extends DevicesEvent {
  const DevicesStarted();
}

/// Asks for the devices anew.
class DevicesRefreshRequested extends DevicesEvent {
  const DevicesRefreshRequested();
}

class DeviceSelected extends DevicesEvent {
  const DeviceSelected(this.device);

  final Device device;
}
