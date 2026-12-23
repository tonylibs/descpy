import 'package:descpy_app/core/application/current_value.dart';
import 'package:descpy_app/core/data/app_config.dart';
import 'package:descpy_app/core/data/sidecar/sidecar_process.dart';
import 'package:descpy_app/core/domain/health_repository.dart';
import 'package:descpy_app/core/domain/sidecar.dart';
import 'package:descpy_app/core/domain/sidecar_state.dart';

/// The sidecar that the app starts itself, at once, and stops when disposed.
class OwnSidecar implements Sidecar {
  OwnSidecar({
    required SidecarLaunch launch,
    required Uri baseUrl,
    required HealthRepository health,
  }) {
    _process = SidecarProcess(
      launch: launch,
      baseUrl: baseUrl,
      health: health,
      onChange: (state) => _state.value = state,
    )..start();
  }

  late final SidecarProcess _process;
  final _state = CurrentValue<SidecarState>(const SidecarStarting());

  @override
  SidecarState get state => _state.value;

  @override
  Stream<SidecarState> get states => _state.stream;

  @override
  void startAgain() {
    _state.value = const SidecarStarting();
    _process.start();
  }

  void dispose() {
    _process.dispose();
    _state.close();
  }
}
