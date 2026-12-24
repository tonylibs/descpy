import 'package:descpy_app/core/domain/sidecar.dart';
import 'package:descpy_app/core/domain/sidecar_state.dart';

/// A sidecar that someone else starts, as during development.
///
/// It always counts as running: only a health check can tell whether it answers.
class ExternalSidecar implements Sidecar {
  const ExternalSidecar();

  @override
  SidecarState get state => const SidecarRunning();

  @override
  Stream<SidecarState> get states => Stream.value(state);

  @override
  void startAgain() {}
}
