import 'dart:async';
import 'dart:convert';

import 'package:descpy_app/core/api/health_report.dart';
import 'package:descpy_app/core/api/sidecar_api.dart';
import 'package:descpy_app/core/api/sidecar_exception.dart';
import 'package:http/http.dart' as http;

class HttpSidecarApi implements SidecarApi {
  HttpSidecarApi({
    required this.baseUrl,
    required this.client,
    this.timeout = _defaultTimeout,
  });

  // Longer than the sidecar's own five-second limit for the health check.
  static const _defaultTimeout = Duration(seconds: 10);

  final Uri baseUrl;
  final http.Client client;
  final Duration timeout;

  @override
  Future<HealthReport> fetchHealth() async {
    final response = await _send(client.get(baseUrl.resolve('/health')));
    return switch (_decodeObject(response)) {
      {'healthy': true} => const Healthy(),
      {
        'healthy': false,
        'reason': final String reason,
        'hint': final String hint,
      } =>
        Unhealthy(reason: reason, hint: hint),
      _ => throw const SidecarResponseException(
        'unexpected response from sidecar',
      ),
    };
  }

  @override
  Future<void> openMirror() async {
    await _send(client.post(baseUrl.resolve('/poc/mirror')));
  }

  Future<http.Response> _send(Future<http.Response> request) async {
    final http.Response response;
    try {
      response = await request.timeout(timeout);
    } on http.ClientException {
      throw const SidecarUnreachableException();
    } on TimeoutException {
      throw const SidecarUnreachableException();
    }
    if (response.statusCode >= 200 && response.statusCode < 300) {
      return response;
    }
    throw SidecarResponseException(_errorMessage(response));
  }

  String _errorMessage(http.Response response) {
    if (_decodeObject(response) case {'detail': final String detail}) {
      return detail;
    }
    return 'sidecar returned HTTP ${response.statusCode}';
  }

  /// Returns null when the body is not a JSON object.
  Map<String, Object?>? _decodeObject(http.Response response) {
    try {
      final decoded = jsonDecode(response.body);
      return decoded is Map<String, Object?> ? decoded : null;
    } on FormatException {
      return null;
    }
  }
}
