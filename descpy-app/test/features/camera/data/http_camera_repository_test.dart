import 'dart:async';
import 'dart:convert';

import 'package:descpy_app/core/data/sidecar_client.dart';
import 'package:descpy_app/core/domain/device.dart';
import 'package:descpy_app/core/domain/sidecar_exception.dart';
import 'package:descpy_app/features/camera/data/http_camera_repository.dart';
import 'package:descpy_app/features/camera/domain/camera_settings.dart';
import 'package:descpy_app/features/camera/domain/camera_support.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

const settingsJson = {
  'facing': 'front',
  'quality': '1440p',
  'rotation': 270,
  'microphone': true,
};
const settings = CameraSettings(
  facing: CameraFacing.front,
  quality: CameraQuality.qhd,
  rotation: CameraRotation.counterclockwise,
  microphone: true,
);

void main() {
  HttpCameraRepository apiFor(MockClientHandler handler) =>
      HttpCameraRepository(
        SidecarClient(
          baseUrl: Uri.parse('http://127.0.0.1:8000'),
          client: MockClient(handler),
        ),
      );

  Matcher failsWith(String message) => throwsA(
    isA<SidecarResponseException>().having(
      (error) => error.message,
      'message',
      message,
    ),
  );

  group('fetchCameraSettings', () {
    test('parses GET /camera/settings', () async {
      late http.Request sent;
      final api = apiFor((request) async {
        sent = request;
        return http.Response(jsonEncode(settingsJson), 200);
      });

      expect(await api.fetchCameraSettings(), settings);
      expect(sent.method, 'GET');
      expect(sent.url.path, '/camera/settings');
    });

    for (final (name, body) in [
      ('not json', 'broken'),
      ('missing fields', '{"facing": "back"}'),
      ('unknown facing', jsonEncode({...settingsJson, 'facing': 'external'})),
      ('unknown quality', jsonEncode({...settingsJson, 'quality': '4K'})),
      ('unknown rotation', jsonEncode({...settingsJson, 'rotation': 45})),
      ('text rotation', jsonEncode({...settingsJson, 'rotation': '90'})),
      ('number microphone', jsonEncode({...settingsJson, 'microphone': 1})),
    ]) {
      test('rejects a malformed response: $name', () {
        final api = apiFor((_) async => http.Response(body, 200));
        expect(
          api.fetchCameraSettings(),
          failsWith('unexpected response from sidecar'),
        );
      });
    }
  });

  group('runCamera', () {
    test('posts the settings to POST /camera/run', () async {
      late http.Request sent;
      final api = apiFor((request) async {
        sent = request;
        return http.Response('', 202);
      });

      await api.runCamera(serial: '1A2B3C4D', settings: settings);

      expect(sent.method, 'POST');
      expect(sent.url.path, '/camera/run');
      expect(jsonDecode(sent.body), {'serial': '1A2B3C4D', ...settingsJson});
    });

    for (final status in [409, 502]) {
      test('reports the detail of a $status', () {
        final api = apiFor(
          (_) async => http.Response('{"detail": "Try again."}', status),
        );
        expect(
          api.runCamera(serial: '1A', settings: settings),
          failsWith('Try again.'),
        );
      });
    }

    // Widget tests have a fake clock.
    testWidgets('waits 12 seconds, unlike other calls', (tester) async {
      final api = apiFor((_) async {
        await Future<void>.delayed(const Duration(seconds: 12));
        return http.Response(jsonEncode(settingsJson), 202);
      });
      final results = <String>[];

      Future<void> record(String name, Future<void> call) async {
        try {
          await call;
          results.add(name);
        } on SidecarException catch (error) {
          results.add('$name: ${error.runtimeType}');
        }
      }

      unawaited(
        record('open', api.runCamera(serial: '1A', settings: settings)),
      );
      unawaited(record('fetch', api.fetchCameraSettings()));
      await tester.pump(const Duration(seconds: 12));

      expect(results, ['fetch: SidecarUnreachableException', 'open']);
    });

    testWidgets('gives up after 30 seconds', (tester) async {
      final api = apiFor((_) async {
        await Future<void>.delayed(const Duration(seconds: 31));
        return http.Response('', 202);
      });
      Object? failure;
      Future<void> open() async {
        try {
          await api.runCamera(serial: '1A', settings: settings);
        } on SidecarException catch (error) {
          failure = error;
        }
      }

      unawaited(open());
      await tester.pump(const Duration(seconds: 29));
      expect(failure, isNull);
      await tester.pump(const Duration(seconds: 1));
      expect(failure, isA<SidecarUnreachableException>());
      await tester.pump(const Duration(seconds: 1));
    });
  });

  for (final (level, isTooOld) in [(30, true), (31, false), (null, false)]) {
    test('API level $level is too old for Camera: $isTooOld', () {
      final device = Device(
        name: 'Phone',
        serial: '1A',
        state: DeviceState.ready,
        apiLevel: level,
      );
      expect(device.isTooOldForCamera, isTooOld);
    });
  }
}
