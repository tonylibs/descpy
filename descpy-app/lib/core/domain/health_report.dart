import 'package:equatable/equatable.dart';

/// The sidecar's answer to whether descpy is ready to mirror.
sealed class HealthReport extends Equatable {
  const HealthReport();

  @override
  List<Object?> get props => const [];
}

class Healthy extends HealthReport {
  const Healthy();
}

/// Both texts come from the sidecar and are written for users.
class Unhealthy extends HealthReport {
  const Unhealthy({required this.reason, required this.hint});

  final String reason;
  final String hint;

  @override
  List<Object?> get props => [reason, hint];
}
