import 'package:descpy_app/core/domain/health_report.dart';

/// Asks whether descpy is ready. Failures throw a `SidecarException`.
abstract interface class HealthRepository {
  Future<HealthReport> fetchHealth();
}
