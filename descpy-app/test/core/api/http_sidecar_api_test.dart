import 'dart:async';
import 'dart:convert';

import 'package:descpy_app/core/api/device.dart';
import 'package:descpy_app/core/api/health_report.dart';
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
  test('fetches a healthy report from GET /health', () async {
    final api = apiWith((request) async {
      expect(request.method, 'GET');
      expect(request.url.toString(), 'http://127.0.0.1:8000/health');
      return http.Response('{"healthy":true,"reason":null,"hint":null}', 200);
    });

    expect(await api.fetchHealth(), isA<Healthy>());
  });

  test('fetches the reason and hint of an unhealthy report', () async {
    final api = apiWith(
      (_) async => http.Response(
        '{"healthy":false,"reason":"It broke.","hint":"Fix it."}',
        200,
      ),
    );

    expect(
      await api.fetchHealth(),
      isA<Unhealthy>()
          .having((report) => report.reason, 'reason', 'It broke.')
          .having((report) => report.hint, 'hint', 'Fix it.'),
    );
  });

  test('fetches devices in each state from GET /devices', () async {
    final api = apiWith((request) async {
      expect(request.method, 'GET');
      expect(request.url.toString(), 'http://127.0.0.1:8000/devices');
      return http.Response(
        '{"devices":['
        '{"name":"Pixel 8","serial":"1A","state":"ready"},'
        '{"name":"2B","serial":"2B","state":"unauthorized"},'
        '{"name":"Moto G","serial":"3C","state":"offline"}]}',
        200,
      );
    });

    final devices = await api.fetchDevices();

    expect(devices.map((d) => (d.name, d.serial, d.state)), [
      ('Pixel 8', '1A', DeviceState.ready),
      ('2B', '2B', DeviceState.unauthorized),
      ('Moto G', '3C', DeviceState.offline),
    ]);
  });

  test('fetches an empty device list', () async {
    final api = apiWith((_) async => http.Response('{"devices":[]}', 200));

    expect(await api.fetchDevices(), isEmpty);
  });

  test('reads device names as UTF-8', () async {
    const body =
        '{"devices":[{"name":"Điện thoại","serial":"1A","state":"ready"}]}';
    final api = apiWith(
      (_) async => http.Response.bytes(
        utf8.encode(body),
        200,
        headers: {'content-type': 'application/json'},
      ),
    );

    expect((await api.fetchDevices()).single.name, 'Điện thoại');
  });

  for (final body in [
    '<html>',
    '[]',
    '{}',
    '{"devices":null}',
    '{"devices":["1A"]}',
    '{"devices":[{"serial":"1A","state":"ready"}]}',
    '{"devices":[{"name":"Pixel 8","state":"ready"}]}',
    '{"devices":[{"name":"Pixel 8","serial":"1A"}]}',
    '{"devices":[{"name":"Pixel 8","serial":"1A","state":"lost"}]}',
  ]) {
    test('rejects an unexpected devices body: $body', () async {
      final api = apiWith((_) async => http.Response(body, 200));

      await expectLater(
        api.fetchDevices(),
        throwsResponseError('unexpected response from sidecar'),
      );
    });
  }

  test('mirrors a device by posting its serial to /poc/mirror', () async {
    final api = apiWith((request) async {
      expect(request.method, 'POST');
      expect(request.url.path, '/poc/mirror');
      expect(request.headers['content-type'], startsWith('application/json'));
      expect(jsonDecode(request.body), {'serial': '1A2B3C4D'});
      return http.Response('', 202);
    });

    await api.openMirror('1A2B3C4D');
  });

  test('reports the detail message of an error response', () async {
    final api = apiWith(
      (_) async => http.Response('{"detail":"scrcpy unavailable"}', 503),
    );

    await expectLater(
      api.openMirror('1A'),
      throwsResponseError('scrcpy unavailable'),
    );
  });

  test('reports the status when an error response has no detail', () async {
    final api = apiWith((_) async => http.Response('<html>', 500));

    await expectLater(
      api.openMirror('1A'),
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
      final api = apiWith((_) async => http.Response(body, 200));

      await expectLater(
        api.fetchHealth(),
        throwsResponseError('unexpected response from sidecar'),
      );
    });
  }

  test('rejects a health body that is not valid UTF-8', () async {
    final api = apiWith(
      (_) async => http.Response.bytes(
        [0xff, 0xfe],
        200,
        headers: {'content-type': 'application/json'},
      ),
    );

    await expectLater(
      api.fetchHealth(),
      throwsResponseError('unexpected response from sidecar'),
    );
  });

  test('reports a failed connection as unreachable', () async {
    final api = apiWith((_) async => throw http.ClientException('refused'));

    await expectLater(
      api.fetchHealth(),
      throwsA(isA<SidecarUnreachableException>()),
    );
  });

  test('reports a timeout as unreachable', () async {
    final api = apiWith(
      (_) => Completer<http.Response>().future,
      timeout: const Duration(milliseconds: 10),
    );

    await expectLater(
      api.openMirror('1A'),
      throwsA(isA<SidecarUnreachableException>()),
    );
  });
}
