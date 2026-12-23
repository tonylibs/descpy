import 'package:descpy_app/core/domain/health_state.dart';
import 'package:descpy_app/di/dependencies.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

// Temporary, for the features that don't have a bloc yet. They only forward
// `HealthMonitor`, and are deleted once the last feature has moved.

final healthProvider = NotifierProvider<_HealthNotifier, HealthState>(
  _HealthNotifier.new,
);

class _HealthNotifier extends Notifier<HealthState> {
  @override
  HealthState build() {
    final monitor = ref.watch(healthMonitorProvider);
    final changes = monitor.states.listen((next) => state = next);
    ref.onDispose(changes.cancel);
    return monitor.state;
  }
}

final isHealthyProvider = Provider<bool>(
  (ref) => ref.watch(healthProvider.select((health) => health.isHealthy)),
);

final canMirrorProvider = Provider<bool>(
  (ref) => ref.watch(healthProvider.select((health) => health.canMirror)),
);
