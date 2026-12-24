import 'package:descpy_app/core/domain/health_state.dart';
import 'package:descpy_app/core/domain/sidecar_exception.dart';
import 'package:descpy_app/core/domain/sidecar_state.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  const unreachable = SidecarUnreachableException();

  for (final (sidecar, error, expected) in <(SidecarState, Object?, bool)>[
    (const SidecarRunning(), unreachable, true),
    (const SidecarFailed(SidecarFailure.keptStopping), unreachable, true),
    (const SidecarRunning(), null, false),
    (const SidecarRunning(), const SidecarResponseException('odd'), false),
    (const SidecarStarting(), unreachable, false),
    (const SidecarRestarting(), unreachable, false),
  ]) {
    test('service is ${expected ? '' : 'not '}down: '
        '${sidecar.runtimeType}, error ${error.runtimeType}', () {
      final state = HealthState(sidecar: sidecar, error: error);
      expect(state.isServiceDown, expected);
    });
  }
}
