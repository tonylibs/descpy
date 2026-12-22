import 'package:descpy_app/core/sidecar/sidecar_provider.dart';
import 'package:descpy_app/core/sidecar/sidecar_state.dart';

/// The app's own sidecar, driven by the test. It starts no process.
class FakeSidecarNotifier extends SidecarNotifier {
  FakeSidecarNotifier([this._initial = const SidecarStarting()]);

  final SidecarState _initial;
  var _startsAgain = 0;

  /// How often Retry started it again.
  int countStartsAgain() => _startsAgain;

  @override
  SidecarState build() => _initial;

  @override
  void startAgain() {
    _startsAgain++;
    state = const SidecarStarting();
  }

  void become(SidecarState next) => state = next;
}
