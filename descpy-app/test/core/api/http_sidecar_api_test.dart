import 'dart:async';

import 'package:descpy_app/core/api/http_sidecar_api.dart';
import 'package:descpy_app/core/api/sidecar_exception.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

HttpSidecarApi apiWith(MockClientHandler handler, {Duration? timeout}) {
  return HttpSidecarApi(
    baseUrl: Uri.parse('http://127.0.0.1:8000'),
    client: MockClient(handler),
    timeout: timeout ?? const Duration(seconds: 1),
  );
}

Matcher throwsResponseError(String message) => throwsA(
  isA<SidecarResponseException>().having((e) => e.message, 'message', message),
);

void main() {
  test('fetches the version from GET /scrcpy/version', () async {
    final api = apiWith((request) async {
      expect(request.method, 'GET');
      expect(request.url.toString(), 'http://127.0.0.1:8000/scrcpy/version');
      return http.Response(r'{"version":"5.0","path":"C:\\scrcpy.exe"}', 200);
    });

    expect(await api.fetchScrcpyVersion(), '5.0');
  });

  test('opens the mirror with POST /poc/mirror', () async {
    final requests = <String>[];
    final api = apiWith((request) async {
      requests.add('${request.method} ${request.url.path}');
      return http.Response('', 202);
    });

    await api.openMirror();

    expect(requests, ['POST /poc/mirror']);
  });

  test('reports the detail message of an error response', () async {
    final api = apiWith(
      (_) async => http.Response('{"detail":"scrcpy unavailable"}', 503),
    );

    await expectLater(
      api.openMirror(),
      throwsResponseError('scrcpy unavailable'),
    );
  });

  test('reports the status when an error response has no detail', () async {
    final api = apiWith((_) async => http.Response('<html>', 500));

    await expectLater(
      api.openMirror(),
      throwsResponseError('sidecar returned HTTP 500'),
    );
  });

  for (final body in ['<html>', '[]', '{"version":5}']) {
    test('rejects an unexpected version body: $body', () async {
      final api = apiWith((_) async => http.Response(body, 200));

      await expectLater(
        api.fetchScrcpyVersion(),
        throwsResponseError('unexpected response from sidecar'),
      );
    });
  }

  test('rejects a version body that is not valid UTF-8', () async {
    final api = apiWith(
      (_) async => http.Response.bytes(
        [0xff, 0xfe],
        200,
        headers: {'content-type': 'application/json'},
      ),
    );

    await expectLater(
      api.fetchScrcpyVersion(),
      throwsResponseError('unexpected response from sidecar'),
    );
  });

  test('reports a failed connection as unreachable', () async {
    final api = apiWith((_) async => throw http.ClientException('refused'));

    await expectLater(
      api.fetchScrcpyVersion(),
      throwsA(isA<SidecarUnreachableException>()),
    );
  });

  test('reports a timeout as unreachable', () async {
    final api = apiWith(
      (_) => Completer<http.Response>().future,
      timeout: const Duration(milliseconds: 10),
    );

    await expectLater(
      api.openMirror(),
      throwsA(isA<SidecarUnreachableException>()),
    );
  });
}
