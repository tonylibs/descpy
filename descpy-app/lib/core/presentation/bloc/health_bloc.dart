import 'package:descpy_app/core/application/health_monitor.dart';
import 'package:descpy_app/core/domain/health_state.dart';
import 'package:descpy_app/core/domain/sidecar_exception.dart';
import 'package:flutter_bloc/flutter_bloc.dart';

part 'health_event.dart';

/// Whether descpy can be used, for the page.
class HealthBloc extends Bloc<HealthEvent, HealthState> {
  HealthBloc(this._monitor) : super(_monitor.state) {
    on<HealthStarted>(
      (_, emit) => emit.onEach(
        _monitor.states,
        onData: (next) {
          _reportUnexpected(next);
          emit(next);
        },
      ),
    );
    on<HealthCheckRequested>((_, _) => _monitor.check());
    on<HealthServiceRestartRequested>((_, _) => _monitor.startSidecarAgain());
  }

  final HealthMonitor _monitor;

  void _reportUnexpected(HealthState next) {
    final error = next.error;
    if (error == null || error is SidecarException) return;
    // A repeated check carries the same error until it ends.
    if (!identical(error, state.error)) addError(error, next.stackTrace);
  }
}
