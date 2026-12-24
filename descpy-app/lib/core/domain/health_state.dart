import 'package:descpy_app/core/domain/health_report.dart';
import 'package:descpy_app/core/domain/sidecar_exception.dart';
import 'package:descpy_app/core/domain/sidecar_state.dart';
import 'package:equatable/equatable.dart';

/// What is known about whether descpy can be used.
class HealthState extends Equatable {
  const HealthState({
    required this.sidecar,
    this.report,
    this.error,
    this.stackTrace,
    this.isChecking = true,
    this.isFirstCheck = true,
  });

  final SidecarState sidecar;

  /// The last answer. Kept during a restart, and null after a failed check.
  final HealthReport? report;

  /// Why the last check failed. Kept while the user has it repeated.
  final Object? error;

  /// Where [error] comes from, for the log.
  final StackTrace? stackTrace;

  /// Whether an answer is awaited, also while the sidecar starts.
  final bool isChecking;

  /// Whether no check has ended yet.
  final bool isFirstCheck;

  /// Whether the last health check was good. Stays true during a restart, so that
  /// the page can keep what it shows.
  bool get isHealthy => error == null && report is Healthy;

  /// Whether session actions may be used.
  bool get canMirror => isHealthy && sidecar is SidecarRunning;

  /// Whether the service gives no answer, and isn't about to start either.
  bool get isServiceDown =>
      error is SidecarUnreachableException &&
      switch (sidecar) {
        SidecarStarting() || SidecarRestarting() => false,
        SidecarRunning() || SidecarFailed() => true,
      };

  @override
  List<Object?> get props => [sidecar, report, error, isChecking, isFirstCheck];
}
