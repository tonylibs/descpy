import 'dart:async';
import 'dart:convert';

import 'package:descpy_app/core/data/http_health_repository.dart';
import 'package:descpy_app/core/data/sidecar_client.dart';
import 'package:descpy_app/core/domain/sidecar_exception.dart';
import 'package:descpy_app/features/apps/data/http_apps_repository.dart';
import 'package:descpy_app/features/apps/domain/device_app.dart';
import 'package:fake_async/fake_async.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

import '../../../support/app_icon_png.dart';

void main() {
  final baseUrl = Uri.parse('http://127.0.0.1:8000');
  const chrome = {
    'name': 'Chrome',
    'package': 'com.android.chrome',
    'kind': 'system',
    'asleep': false,
  };

  SidecarClient clientFor(MockClientHandler handler) =>
      SidecarClient(baseUrl: baseUrl, client: MockClient(handler));
  HttpAppsRepository apiFor(MockClientHandler handler) =>
      HttpAppsRepository(clientFor(handler));

  group('fetchDeviceApps', () {
    test('parses the apps in the order of the sidecar', () async {
      late http.Request sent;
      final api = apiFor((request) async {
        sent = request;
        // As FastAPI answers: UTF-8 without naming it.
        return http.Response.bytes(
          utf8.encode(
            jsonEncode({
              'apps': [
                chrome,
                {
                  'name': 'Điện thoại 📞',
                  'package': 'com.example.phone',
                  'kind': 'user',
                  'asleep': true,
                },
              ],
            }),
          ),
          200,
          headers: {'content-type': 'application/json'},
        );
      });

      final apps = await api.fetchDeviceApps('1A2B3C4D');

      expect(sent.method, 'GET');
      expect(sent.url.path, '/devices/1A2B3C4D/apps');
      expect(apps, const [
        DeviceApp(
          name: 'Chrome',
          package: 'com.android.chrome',
          kind: AppKind.system,
        ),
        DeviceApp(
          name: 'Điện thoại 📞',
          package: 'com.example.phone',
          kind: AppKind.user,
          isAsleep: true,
        ),
      ]);
    });

    test('accepts a device without apps', () async {
      final api = apiFor((_) async => http.Response('{"apps": []}', 200));
      expect(await api.fetchDeviceApps('1A2B3C4D'), isEmpty);
    });

    test('encodes an odd serial', () async {
      late http.Request sent;
      final api = apiFor((request) async {
        sent = request;
        return http.Response('{"apps": []}', 200);
      });

      await api.fetchDeviceApps('adb-X (2)/?.local:5555');

      expect(sent.url.pathSegments, [
        'devices',
        'adb-X (2)/?.local:5555',
        'apps',
      ]);
      expect(sent.url.hasQuery, isFalse);
    });

    for (final (name, body) in [
      ('not json', 'broken'),
      ('no apps', '{}'),
      ('not a list', '{"apps": {}}'),
      ('not an object', '{"apps": ["Chrome"]}'),
      (
        'no kind',
        jsonEncode({
          'apps': [
            {...chrome, 'kind': null},
          ],
        }),
      ),
      (
        'no asleep',
        jsonEncode({
          'apps': [
            {...chrome, 'asleep': null},
          ],
        }),
      ),
      (
        'unknown kind',
        jsonEncode({
          'apps': [
            {...chrome, 'kind': 'vendor'},
          ],
        }),
      ),
      (
        'empty name',
        jsonEncode({
          'apps': [
            {...chrome, 'name': ''},
          ],
        }),
      ),
      (
        'empty package',
        jsonEncode({
          'apps': [
            {...chrome, 'package': ''},
          ],
        }),
      ),
      (
        'repeated package',
        jsonEncode({
          'apps': [chrome, chrome],
        }),
      ),
    ]) {
      test('maps a malformed response ($name) to an exception', () {
        final api = apiFor((_) async => http.Response(body, 200));
        expect(
          api.fetchDeviceApps('1A2B3C4D'),
          throwsA(isA<SidecarResponseException>()),
        );
      });
    }
  });

  group('fetchAppIcons', () {
    test(
      'scopes and validates the batch without trusting extra keys',
      () async {
        late http.Request sent;
        final api = apiFor((request) async {
          sent = request;
          return http.Response(
            jsonEncode({
              'icons': {
                'com.android.chrome': appIconPng,
                'com.example.missing': 'not a PNG',
                'com.example.large': List.filled(30000, 'A').join(),
                'not.requested': appIconPng,
              },
            }),
            200,
          );
        });

        final icons = await api.fetchAppIcons('adb-X (2):5555', [
          'com.android.chrome',
          'com.example.missing',
          'com.example.large',
        ]);

        expect(sent.method, 'POST');
        expect(sent.url.pathSegments, [
          'devices',
          'adb-X (2):5555',
          'apps',
          'icons',
        ]);
        expect(sent.headers['x-descpy-app-icons'], '1');
        expect(jsonDecode(sent.body), {
          'packages': [
            'com.android.chrome',
            'com.example.missing',
            'com.example.large',
          ],
        });
        expect(icons.keys, ['com.android.chrome']);
        expect(icons['com.android.chrome'], base64Decode(appIconPng));
      },
    );

    test('treats an empty batch as a normal fallback', () async {
      final api = apiFor((_) async => http.Response('{"icons":{}}', 200));
      expect(await api.fetchAppIcons('local', ['com.example.app']), isEmpty);
    });
  });

  group('runApp', () {
    test('posts only the serial and the package', () async {
      late http.Request sent;
      final api = apiFor((request) async {
        sent = request;
        return http.Response('', 202);
      });

      await api.runApp(serial: '1A2B3C4D', package: 'com.android.chrome');

      expect(sent.method, 'POST');
      expect(sent.url.path, '/apps/run');
      expect(sent.headers['content-type'], startsWith('application/json'));
      expect(jsonDecode(sent.body), {
        'serial': '1A2B3C4D',
        'package': 'com.android.chrome',
      });
    });

    test('names the template, if there is one', () async {
      late http.Request sent;
      final api = apiFor((request) async {
        sent = request;
        return http.Response('', 202);
      });

      await api.runApp(
        serial: '1A2B3C4D',
        package: 'com.android.chrome',
        templateId: 3,
      );

      expect(jsonDecode(sent.body), {
        'serial': '1A2B3C4D',
        'package': 'com.android.chrome',
        'template_id': 3,
      });
    });

    test('fails when the device has no such app', () {
      final api = apiFor(
        (_) async => http.Response('{"detail": "no such app"}', 404),
      );
      expect(
        api.runApp(serial: '1A2B3C4D', package: 'com.android.chrome'),
        throwsA(isA<SidecarResponseException>()),
      );
    });
  });

  group('time limits', () {
    /// How [call] ended when the sidecar answers after [delay].
    Object? resultAfter(
      Duration delay,
      Future<Object?> Function(SidecarClient client) call,
    ) {
      return fakeAsync((async) {
        final client = clientFor((_) async {
          await Future<void>.delayed(delay);
          return http.Response('{"apps": [], "healthy": true}', 200);
        });
        Object? result = 'pending';
        unawaited(() async {
          try {
            await call(client);
            result = 'done';
          } on SidecarException catch (error) {
            result = error;
          }
        }());
        async.elapse(delay);
        return result;
      });
    }

    for (final (name, call) in [
      (
        'listing',
        (SidecarClient client) =>
            HttpAppsRepository(client).fetchDeviceApps('1A2B3C4D'),
      ),
      (
        'opening',
        (SidecarClient client) =>
            HttpAppsRepository(client)
                .runApp(serial: '1A2B3C4D', package: 'a.b'),
      ),
    ]) {
      test('$name an app may take longer than the sidecar allows', () {
        expect(resultAfter(const Duration(seconds: 12), call), 'done');
        expect(resultAfter(const Duration(seconds: 34), call), 'done');
        expect(
          resultAfter(const Duration(seconds: 36), call),
          isA<SidecarUnreachableException>(),
        );
      });
    }

    test('other calls keep their limit', () {
      expect(
        resultAfter(
          const Duration(seconds: 12),
          (client) => HttpHealthRepository(client).fetchHealth(),
        ),
        isA<SidecarUnreachableException>(),
      );
    });
  });
}
