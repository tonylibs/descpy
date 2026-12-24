import 'dart:async';

import 'package:descpy_app/core/data/http_health_repository.dart';
import 'package:descpy_app/core/data/sidecar_client.dart';
import 'package:descpy_app/core/domain/health_report.dart';
import 'package:descpy_app/core/domain/sidecar_exception.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

SidecarClient clientWith(MockClientHandler handler, {Duration? timeout}) {
  return SidecarClient(
    baseUrl: Uri.parse('http://127.0.0.1:8000'),
    client: MockClient(handler),
    timeout: timeout ?? const Duration(seconds: 1),
  );
}

Matcher throwsResponseError(String message) => throwsA(
  isA<SidecarResponseException>().having((e) => e.message, 'message', message),
);

Future<void> runOn(SidecarClient client) =>
    client.post(const ['mirror', 'run'], body: const <String, Object?>{});

void main() {
  test('fetches a healthy report from GET /health', () async {
    final client = clientWith((request) async {
      expect(request.method, 'GET');
      expect(request.url.toString(), 'http://127.0.0.1:8000/health');
      return http.Response('{"healthy":true,"reason":null,"hint":null}', 200);
    });

    expect(await HttpHealthRepository(client).fetchHealth(), isA<Healthy>());
  });

  test('fetches the reason and hint of an unhealthy report', () async {
    final client = clientWith(
      (_) async => http.Response(
        '{"healthy":false,"reason":"It broke.","hint":"Fix it."}',
        200,
      ),
    );

    expect(
      await HttpHealthRepository(client).fetchHealth(),
      isA<Unhealthy>()
          .having((report) => report.reason, 'reason', 'It broke.')
          .having((report) => report.hint, 'hint', 'Fix it.'),
    );
  });

  test('reports the detail message of an error response', () async {
    final client = clientWith(
      (_) async => http.Response('{"detail":"scrcpy unavailable"}', 503),
    );

    await expectLater(runOn(client), throwsResponseError('scrcpy unavailable'));
  });

  test('reports the status when an error response has no detail', () async {
    final client = clientWith((_) async => http.Response('<html>', 500));

    await expectLater(
      runOn(client),
      throwsResponseError('sidecar returned HTTP 500'),
    );
  });

  for (final body in [
    '<html>',
    '[]',
    '{}',
    '{"healthy":"yes"}',
    '{"healthy":false,"reason":"It broke.","hint":null}',
    '{"healthy":false,"reason":null,"hint":"Fix it."}',
  ]) {
    test('rejects an unexpected health body: $body', () async {
      final client = clientWith((_) async => http.Response(body, 200));

      await expectLater(
        HttpHealthRepository(client).fetchHealth(),
        throwsResponseError('unexpected response from sidecar'),
      );
    });
  }

  test('rejects a health body that is not valid UTF-8', () async {
    final client = clientWith(
      (_) async => http.Response.bytes(
        [0xff, 0xfe],
        200,
        headers: {'content-type': 'application/json'},
      ),
    );

    await expectLater(
      HttpHealthRepository(client).fetchHealth(),
      throwsResponseError('unexpected response from sidecar'),
    );
  });

  test('reports a failed connection as unreachable', () async {
    final client = clientWith(
      (_) async => throw http.ClientException('refused'),
    );

    await expectLater(
      HttpHealthRepository(client).fetchHealth(),
      throwsA(isA<SidecarUnreachableException>()),
    );
  });

  test('reports a timeout as unreachable', () async {
    final client = clientWith(
      (_) => Completer<http.Response>().future,
      timeout: const Duration(milliseconds: 10),
    );

    await expectLater(
      runOn(client),
      throwsA(isA<SidecarUnreachableException>()),
    );
  });
}
