import 'package:descpy_app/core/data/sidecar_client.dart';
import 'package:descpy_app/core/domain/health_report.dart';
import 'package:descpy_app/core/domain/health_repository.dart';

class HttpHealthRepository implements HealthRepository {
  const HttpHealthRepository(this._client);

  final SidecarClient _client;

  @override
  Future<HealthReport> fetchHealth() =>
      _client.get(const ['health'], parse: _parseReport);

  static HealthReport _parseReport(Object? body) => switch (body) {
    {'healthy': true} => const Healthy(),
    {
      'healthy': false,
      'reason': final String reason,
      'hint': final String hint,
    } =>
      Unhealthy(reason: reason, hint: hint),
    _ => throw const FormatException('invalid health report'),
  };
}
