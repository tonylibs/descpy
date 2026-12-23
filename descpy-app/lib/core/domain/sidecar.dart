import 'package:descpy_app/core/domain/sidecar_state.dart';

/// The local service that the app talks to, as something that can be started.
abstract interface class Sidecar {
  SidecarState get state;

  /// The current state, and then every change.
  Stream<SidecarState> get states;

  /// Starts the app's own sidecar again, in place of one that still runs. Does
  /// nothing when someone else starts it.
  void startAgain();
}
