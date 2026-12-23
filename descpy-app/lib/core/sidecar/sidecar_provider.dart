import 'package:descpy_app/core/api/sidecar_api_provider.dart';
import 'package:descpy_app/core/data/app_config.dart';
import 'package:descpy_app/core/data/sidecar/sidecar_process.dart';
import 'package:descpy_app/core/domain/sidecar_state.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

/// What the app's own sidecar is doing. It starts when this is first used.
///
/// When someone else starts the sidecar, as during development, the state is
/// always [SidecarRunning]: only `healthProvider` can tell whether it answers.
final sidecarProvider = NotifierProvider<SidecarNotifier, SidecarState>(
  SidecarNotifier.new,
);

class SidecarNotifier extends Notifier<SidecarState> {
  SidecarProcess? _process;

  @override
  SidecarState build() {
    final config = ref.watch(appConfigProvider);
    final launch = config.sidecarLaunch;
    if (launch == null) return const SidecarRunning();
    final process = SidecarProcess(
      launch: launch,
      baseUrl: config.sidecarBaseUrl,
      api: ref.watch(sidecarApiProvider),
      onChange: (state) => this.state = state,
    );
    ref.onDispose(process.dispose);
    _process = process..start();
    return const SidecarStarting();
  }

  /// Starts the app's own sidecar again, in place of one that still runs. Does
  /// nothing when someone else starts it.
  void startAgain() {
    final process = _process;
    if (process == null) return;
    state = const SidecarStarting();
    process.start();
  }
}
