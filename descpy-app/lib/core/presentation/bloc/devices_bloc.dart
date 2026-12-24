import 'package:descpy_app/core/application/device_monitor.dart';
import 'package:descpy_app/core/application/health_monitor.dart';
import 'package:descpy_app/core/domain/device.dart';
import 'package:descpy_app/core/domain/devices_state.dart';
import 'package:descpy_app/core/domain/sidecar_exception.dart';
import 'package:flutter_bloc/flutter_bloc.dart';

part 'devices_event.dart';

/// The attached devices, followed only while descpy is healthy.
class DevicesBloc extends Bloc<DevicesEvent, DevicesState> {
  DevicesBloc({required this._health, required this._devices})
    : super(_devices.state) {
    on<DevicesStarted>(_onStarted);
    on<DevicesRefreshRequested>((_, _) {
      // Would follow them again after they were stopped.
      if (_health.state.isHealthy) _devices.refresh();
    });
    on<DeviceSelected>((event, _) => _devices.select(event.device));
  }

  final HealthMonitor _health;
  final DeviceMonitor _devices;

  Future<void> _onStarted(DevicesStarted event, Emitter<DevicesState> emit) =>
      Future.wait([
        emit.onEach(
          _health.states.map((health) => health.isHealthy).distinct(),
          onData: (isHealthy) =>
              isHealthy ? _devices.follow() : _devices.stop(),
        ),
        emit.onEach(
          _devices.states,
          onData: (next) {
            final error = next.error;
            if (error != null && _startsFailing(next)) {
              _onFailure(error, next.stackTrace);
            }
            emit(next);
          },
        ),
      ]);

  /// Whether [next], which has an error, is the first of a series of failures.
  bool _startsFailing(DevicesState next) =>
      !next.isLoading && (state.error == null || state.isLoading);

  void _onFailure(Object error, StackTrace? stackTrace) {
    if (error is! SidecarException) addError(error, stackTrace);
    // The service may have stopped, or a component may have broken.
    _health.check();
  }
}
