part of 'health_bloc.dart';

sealed class HealthEvent {
  const HealthEvent();
}

/// Follows readiness from now on. Sent once, when the bloc is created.
class HealthStarted extends HealthEvent {
  const HealthStarted();
}

/// Checks health again.
class HealthCheckRequested extends HealthEvent {
  const HealthCheckRequested();
}

/// Starts the app's own sidecar again, if there is one, and checks health.
class HealthServiceRestartRequested extends HealthEvent {
  const HealthServiceRestartRequested();
}
