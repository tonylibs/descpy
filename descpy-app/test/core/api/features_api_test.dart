import 'dart:convert';

import 'package:descpy_app/core/api/http_sidecar_api.dart';
import 'package:descpy_app/core/api/sidecar_exception.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

HttpSidecarApi apiWith(MockClientHandler handler) => HttpSidecarApi(
  baseUrl: Uri.parse('http://127.0.0.1:8000'),
  client: MockClient(handler),
  timeout: const Duration(seconds: 1),
);

HttpSidecarApi apiReturning(Object? body) => apiWith(
  (_) async => http.Response.bytes(utf8.encode(jsonEncode(body)), 200),
);

final throwsUnexpectedResponse = throwsA(
  isA<SidecarResponseException>().having(
    (e) => e.message,
    'message',
    'unexpected response from sidecar',
  ),
);

Map<String, Object?> option([Map<String, Object?> changes = const {}]) => {
  'id': 'audio',
  'name': 'Audio',
  'choices': [
    {'value': 'on', 'name': 'On'},
    {'value': 'off', 'name': 'Off'},
  ],
  'default': 'on',
  'value': 'off',
  'depends_on_device': false,
  ...changes,
};

Map<String, Object?> feature([Map<String, Object?> changes = const {}]) => {
  'id': 'mirror',
  'name': 'Mirror',
  'description': 'Show your phone.',
  'options': [option()],
  ...changes,
};

Map<String, Object?> features(List<Object?> items) => {'features': items};

void main() {
  group('features', () {
    test('are fetched from GET /features', () async {
      final api = apiWith((request) async {
        expect(request.method, 'GET');
        expect(request.url.toString(), 'http://127.0.0.1:8000/features');
        return http.Response(
          jsonEncode(
            features([
              feature(),
              feature({
                'id': 'dex',
                'options': [
                  option({'id': 'screen', 'depends_on_device': true}),
                ],
              }),
            ]),
          ),
          200,
        );
      });

      final [mirror, dex] = await api.fetchFeatures();

      expect(mirror.id, 'mirror');
      expect(mirror.name, 'Mirror');
      expect(mirror.description, 'Show your phone.');
      final audio = mirror.options.single;
      expect(audio.id, 'audio');
      expect(audio.name, 'Audio');
      expect(audio.value, 'off');
      expect(audio.dependsOnDevice, isFalse);
      expect(
        [for (final choice in audio.choices) (choice.value, choice.name)],
        [('on', 'On'), ('off', 'Off')],
      );
      expect(dex.id, 'dex');
      expect(dex.options.single.dependsOnDevice, isTrue);
    });

    for (final (name, body) in [
      ('a list', <Object?>[]),
      ('no features', <String, Object?>{}),
      ('a feature without a name', features([feature()..remove('name')])),
      (
        'a feature with odd options',
        features([
          feature({'options': null}),
        ]),
      ),
      ('a repeated feature', features([feature(), feature()])),
      (
        'a repeated option',
        features([
          feature({
            'options': [option(), option()],
          }),
        ]),
      ),
      (
        'an option without choices',
        features([
          feature({
            'options': [option()..remove('choices')],
          }),
        ]),
      ),
      (
        'a value that is no choice',
        features([
          feature({
            'options': [
              option({'value': 'loud'}),
            ],
          }),
        ]),
      ),
      (
        'a repeated choice',
        features([
          feature({
            'options': [
              option({
                'choices': [
                  {'value': 'off', 'name': 'Off'},
                  {'value': 'off', 'name': 'Off'},
                ],
              }),
            ],
          }),
        ]),
      ),
    ]) {
      test('reject $name', () async {
        await expectLater(
          apiReturning(body).fetchFeatures(),
          throwsUnexpectedResponse,
        );
      });
    }
  });

  group('choices', () {
    test('are fetched for a device', () async {
      final api = apiWith((request) async {
        expect(request.method, 'GET');
        expect(
          request.url.toString(),
          'http://127.0.0.1:8000/features/mirror/options/screen/choices'
          '?serial=adb-X+%282%29._adb',
        );
        return http.Response(
          jsonEncode({
            'choices': [
              {'value': '0', 'name': 'Main screen'},
              {'value': '2', 'name': 'Screen 2'},
            ],
            'value': '2',
          }),
          200,
        );
      });

      final result = await api.fetchChoices(
        featureId: 'mirror',
        optionId: 'screen',
        serial: 'adb-X (2)._adb',
      );

      expect(result.value, '2');
      expect(
        [for (final choice in result.choices) choice.name],
        ['Main screen', 'Screen 2'],
      );
    });

    for (final (name, body) in [
      ('no value', {'choices': <Object?>[]}),
      (
        'a value that is no choice',
        {
          'choices': [
            {'value': '0', 'name': 'Main screen'},
          ],
          'value': '2',
        },
      ),
    ]) {
      test('reject $name', () async {
        await expectLater(
          apiReturning(body)
              .fetchChoices(featureId: 'f', optionId: 'o', serial: 's'),
          throwsUnexpectedResponse,
        );
      });
    }
  });

  test('runs a feature by posting the serial and the options', () async {
    final api = apiWith((request) async {
      expect(request.method, 'POST');
      expect(request.url.path, '/features/mirror/run');
      expect(request.headers['content-type'], startsWith('application/json'));
      expect(jsonDecode(request.body), {
        'serial': '1A2B3C4D',
        'options': {'audio': 'off'},
      });
      return http.Response('', 202);
    });

    await api.runFeature(
      featureId: 'mirror',
      serial: '1A2B3C4D',
      options: {'audio': 'off'},
    );
  });
}
