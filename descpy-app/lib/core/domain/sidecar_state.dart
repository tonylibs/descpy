import 'package:equatable/equatable.dart';

/// Why the app's sidecar isn't running.
enum SidecarFailure {
  /// Its executable isn't there.
  filesMissing,

  /// It couldn't be started, exited early or didn't answer in time.
  couldNotStart,

  /// It stopped again and again.
  keptStopping,
}

/// What the app's own sidecar is doing.
sealed class SidecarState extends Equatable {
  const SidecarState();

  @override
  List<Object?> get props => const [];
}

/// Started for the first time or by Retry, and not answering yet.
class SidecarStarting extends SidecarState {
  const SidecarStarting();
}

/// Answering. Also the state when someone else starts the sidecar.
class SidecarRunning extends SidecarState {
  const SidecarRunning();
}

/// Stopped by itself, and being started again.
class SidecarRestarting extends SidecarState {
  const SidecarRestarting();
}

/// Not running, and not started again before the user asks for it.
class SidecarFailed extends SidecarState {
  const SidecarFailed(this.reason);

  final SidecarFailure reason;

  @override
  List<Object?> get props => [reason];
}
