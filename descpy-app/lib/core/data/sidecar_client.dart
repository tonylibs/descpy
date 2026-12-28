import 'dart:async';
import 'dart:convert';

import 'package:descpy_app/core/domain/sidecar_exception.dart';
import 'package:http/http.dart' as http;

/// Sends requests to descpy-api for the repositories.
///
/// Every failure becomes a [SidecarException], including an answer that a
/// `parse` function rejects with a [FormatException].
class SidecarClient {
  SidecarClient({
    required this.baseUrl,
    required this.client,
    this.timeout = _defaultTimeout,
  });

  // Longer than the sidecar's own limits: five seconds for the health check, seven
  // for listing devices with their names, and eight for listing a device's screens.
  static const _defaultTimeout = Duration(seconds: 10);

  static const unexpectedResponse = SidecarResponseException(
    'unexpected response from sidecar',
  );

  final Uri baseUrl;

  /// For requests that this class has no method for.
  final http.Client client;

  /// How long to wait for an answer, unless a call says otherwise.
  final Duration timeout;

  Uri url(List<String> path) => baseUrl.replace(pathSegments: path);

  Future<T> get<T>(
    List<String> path, {
    required T Function(Object? body) parse,
    Duration? timeout,
  }) async => _parse(await _send(client.get(url(path)), timeout), parse);

  /// Sends [body] and ignores what a successful answer contains.
  Future<void> post(
    List<String> path, {
    required Object body,
    Duration? timeout,
  }) => _post(path, body: body, timeout: timeout);

  /// Sends [body] and returns the answer, if it has at most [maxBytes].
  Future<T> postForAnswer<T>(
    List<String> path, {
    required Object body,
    Map<String, String> headers = const {},
    int? maxBytes,
    required T Function(Object? body) parse,
  }) async {
    final response = await _post(path, body: body, headers: headers);
    if (maxBytes != null && response.bodyBytes.length > maxBytes) {
      throw unexpectedResponse;
    }
    return _parse(response, parse);
  }

  /// Like [post], to replace something.
  Future<void> put(List<String> path, {required Object body}) =>
      _put(path, body: body);

  /// Like [put], and returns the answer.
  Future<T> putForAnswer<T>(
    List<String> path, {
    required Object body,
    required T Function(Object? body) parse,
  }) async => _parse(await _put(path, body: body), parse);

  /// Ignores what a successful answer contains.
  Future<void> delete(List<String> path) =>
      _send(client.delete(url(path)), null);

  /// What [response], which isn't successful, says about the failure.
  SidecarResponseException errorOf(http.Response response) =>
      SidecarResponseException(switch (_decodeObject(response)) {
        {'detail': final String detail} => detail,
        _ => 'sidecar returned HTTP ${response.statusCode}',
      }, statusCode: response.statusCode);

  static bool isSuccess(int statusCode) =>
      statusCode >= 200 && statusCode < 300;

  Future<http.Response> _post(
    List<String> path, {
    required Object body,
    Map<String, String> headers = const {},
    Duration? timeout,
  }) => _send(
    client.post(
      url(path),
      headers: {'content-type': 'application/json', ...headers},
      body: jsonEncode(body),
    ),
    timeout,
  );

  Future<http.Response> _put(List<String> path, {required Object body}) =>
      _send(
        client.put(
          url(path),
          headers: const {'content-type': 'application/json'},
          body: jsonEncode(body),
        ),
        null,
      );

  Future<http.Response> _send(
    Future<http.Response> request,
    Duration? timeout,
  ) async {
    final http.Response response;
    try {
      response = await request.timeout(timeout ?? this.timeout);
    } on http.ClientException {
      throw const SidecarUnreachableException();
    } on TimeoutException {
      throw const SidecarUnreachableException();
    }
    if (isSuccess(response.statusCode)) return response;
    throw errorOf(response);
  }

  static T _parse<T>(http.Response response, T Function(Object? body) parse) {
    try {
      return parse(_decodeObject(response));
    } on FormatException {
      throw unexpectedResponse;
    }
  }

  /// Returns null when the body is not a JSON object.
  static Map<String, Object?>? _decodeObject(http.Response response) {
    try {
      final decoded = jsonDecode(response.body);
      return decoded is Map<String, Object?> ? decoded : null;
    } on FormatException {
      return null;
    }
  }
}
