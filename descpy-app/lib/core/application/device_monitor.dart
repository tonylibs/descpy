import 'dart:async';

import 'package:descpy_app/core/application/current_value.dart';
import 'package:descpy_app/core/domain/device.dart';
import 'package:descpy_app/core/domain/devices_repository.dart';
import 'package:descpy_app/core/domain/devices_state.dart';
import 'package:descpy_app/core/domain/sidecar_exception.dart';

/// How long to wait before following the devices again after a failure.
const deviceReconnectDelay = Duration(seconds: 1);

/// Follows the attached devices and reconnects whenever the stream ends.
///
/// Without a list yet, or when the sidecar reports an error, the result is an
/// error. With a list, a lost connection keeps that list and marks it as
/// reconnecting.
class DeviceMonitor {
  DeviceMonitor(this._repository);

  final DevicesRepository _repository;
  final _state = CurrentValue(const DevicesState());
  StreamSubscription<List<Device>>? _connection;
  Timer? _retry;

  /// Whether a list arrived since the last start, so that it can be kept.
  var _hasList = false;

  DevicesState get state => _state.value;

  /// The current state, and then every change.
  Stream<DevicesState> get states => _state.stream;

  void follow() {
    _state.value = const DevicesState(isLoading: true);
    _start();
  }

  /// Starts over. What is shown stays until the new list or an error arrives.
  void refresh() {
    _state.value = DevicesState(
      devices: state.devices,
      error: state.error,
      isLoading: true,
      isReconnecting: state.isReconnecting,
      selectedSerial: state.selectedSerial,
    );
    _start();
  }

  /// Closes the connection and forgets the devices and the selection.
  void stop() {
    _disconnect();
    _state.value = const DevicesState();
  }

  /// Ignored when [device] isn't ready any more.
  void select(Device device) {
    if (!_isReady(device.serial, state.devices)) return;
    _state.value = DevicesState(
      devices: state.devices,
      error: state.error,
      isLoading: state.isLoading,
      isReconnecting: state.isReconnecting,
      selectedSerial: device.serial,
    );
  }

  void dispose() {
    _disconnect();
    _state.close();
  }

  void _start() {
    _disconnect();
    _hasList = false;
    _connect();
  }

  void _disconnect() {
    _retry?.cancel();
    unawaited(_connection?.cancel());
    _connection = null;
  }

  void _connect() {
    var hasEnded = false;
    void end(Object error, [StackTrace? stackTrace]) {
      if (hasEnded) return;
      hasEnded = true;
      _connection = null;
      _onFailure(error, stackTrace);
    }

    _connection = _repository.watchDevices().listen(
      _onDevices,
      onError: end,
      onDone: () => end(const SidecarUnreachableException()),
      cancelOnError: true,
    );
  }

  void _onDevices(List<Device> devices) {
    _hasList = true;
    final serial = state.selectedSerial;
    _state.value = DevicesState(
      devices: List.unmodifiable(devices),
      // Cleared for good, so that a device that comes back isn't selected.
      selectedSerial: _isReady(serial, devices) ? serial : null,
    );
  }

  void _onFailure(Object error, StackTrace? stackTrace) {
    if (error is SidecarUnreachableException && _hasList) {
      _state.value = DevicesState(
        devices: state.devices,
        isReconnecting: true,
        selectedSerial: state.selectedSerial,
      );
    } else {
      _hasList = false;
      _state.value = DevicesState(error: error, stackTrace: stackTrace);
    }
    _retry = Timer(deviceReconnectDelay, _connect);
  }

  static bool _isReady(String? serial, List<Device>? devices) =>
      devices?.any((device) => device.isReady && device.serial == serial) ??
      false;
}
