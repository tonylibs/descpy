import 'package:descpy_app/core/domain/sidecar_exception.dart';
import 'package:equatable/equatable.dart';

/// What came of starting something on a device. Null before a launch.
sealed class LaunchStatus extends Equatable {
  const LaunchStatus();

  @override
  List<Object?> get props => const [];
}

class LaunchRunning extends LaunchStatus {
  const LaunchRunning();
}

class LaunchSucceeded extends LaunchStatus {
  const LaunchSucceeded();
}

class LaunchFailed extends LaunchStatus {
  const LaunchFailed(this.message);

  LaunchFailed.from(Object error) : message = launchErrorMessage(error);

  /// Shown to the user.
  final String message;

  @override
  List<Object?> get props => [message];
}

/// Converts a launch failure into a user-facing message.
String launchErrorMessage(Object error) => switch (error) {
  SidecarException(:final message) => message,
  _ => 'unexpected error: $error',
};
