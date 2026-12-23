import 'package:descpy_app/core/application/current_value.dart';
import 'package:descpy_app/core/domain/sidecar.dart';
import 'package:descpy_app/core/domain/sidecar_state.dart';

/// The app's own sidecar, driven by the test. It starts no process.
class FakeSidecar implements Sidecar {
  FakeSidecar([SidecarState initial = const SidecarStarting()])
    : _state = CurrentValue(initial);

  final CurrentValue<SidecarState> _state;
  var _startsAgain = 0;

  /// How often Retry started it again.
  int countStartsAgain() => _startsAgain;

  @override
  SidecarState get state => _state.value;

  @override
  Stream<SidecarState> get states => _state.stream;

  @override
  void startAgain() {
    _startsAgain++;
    become(const SidecarStarting());
  }

  void become(SidecarState next) => _state.value = next;
}
