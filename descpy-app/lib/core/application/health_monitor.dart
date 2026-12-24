import 'dart:async';

import 'package:descpy_app/core/application/current_value.dart';
import 'package:descpy_app/core/domain/health_report.dart';
import 'package:descpy_app/core/domain/health_repository.dart';
import 'package:descpy_app/core/domain/health_state.dart';
import 'package:descpy_app/core/domain/sidecar.dart';
import 'package:descpy_app/core/domain/sidecar_exception.dart';
import 'package:descpy_app/core/domain/sidecar_state.dart';

/// Checks health whenever the sidecar starts running, and when asked to.
class HealthMonitor {
  HealthMonitor(this._repository, this._sidecar)
    : _state = CurrentValue(HealthState(sidecar: _sidecar.state)) {
    _enter(_sidecar.state);
    // Reads the state anew, because `check` may have seen this change already.
    _changes = _sidecar.states.listen((_) {
      if (_sidecar.state != state.sidecar) _enter(_sidecar.state);
    });
  }

  final HealthRepository _repository;
  final Sidecar _sidecar;
  final CurrentValue<HealthState> _state;
  late final StreamSubscription<SidecarState> _changes;

  /// Changes with every check, so that an older one notices that it is outdated.
  var _newestCheck = 0;

  HealthState get state => _state.value;

  /// The current state, and then every change.
  Stream<HealthState> get states => _state.stream;

  /// Checks again and keeps the last result until this one ends. While the sidecar
  /// isn't running, nothing is requested: it is checked anyway once it is.
  void check() {
    // Entering a new state of the sidecar also checks, if that is possible.
    if (_sidecar.state != state.sidecar) return _enter(_sidecar.state);
    if (state.sidecar is! SidecarRunning) return;
    _state.value = HealthState(
      sidecar: state.sidecar,
      report: state.report,
      error: state.error,
      stackTrace: state.stackTrace,
      isFirstCheck: state.isFirstCheck,
    );
    unawaited(_check());
  }

  /// Also replaces a sidecar that runs but doesn't answer, if it is the app's own.
  void startSidecarAgain() {
    _sidecar.startAgain();
    check();
  }

  void dispose() {
    _newestCheck++;
    unawaited(_changes.cancel());
    _state.close();
  }

  void _enter(SidecarState sidecar) {
    _newestCheck++;
    if (sidecar is SidecarFailed) {
      _state.value = HealthState(
        sidecar: sidecar,
        error: const SidecarUnreachableException(),
        isChecking: false,
        isFirstCheck: false,
      );
      return;
    }
    // Without the last error: it is about the sidecar before this one.
    _state.value = HealthState(
      sidecar: sidecar,
      report: state.report,
      isFirstCheck: state.isFirstCheck,
    );
    if (sidecar is SidecarRunning) unawaited(_check());
  }

  Future<void> _check() async {
    final number = ++_newestCheck;
    HealthReport? report;
    Object? error;
    StackTrace? stackTrace;
    try {
      report = await _repository.fetchHealth();
    } catch (caught, trace) {
      error = caught;
      stackTrace = trace;
    }
    if (number != _newestCheck) return;
    _state.value = HealthState(
      sidecar: state.sidecar,
      report: report,
      error: error,
      stackTrace: stackTrace,
      isChecking: false,
      isFirstCheck: false,
    );
  }
}
