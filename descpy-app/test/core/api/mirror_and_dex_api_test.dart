import 'dart:convert';

import 'package:descpy_app/core/api/http_sidecar_api.dart';
import 'package:descpy_app/core/domain/sidecar_exception.dart';
import 'package:descpy_app/core/domain/window_mode.dart';
import 'package:descpy_app/features/dex/domain/dex_settings.dart';
import 'package:descpy_app/features/mirror/domain/device_display.dart';
import 'package:descpy_app/features/mirror/domain/mirror_settings.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

void main() {
  final baseUrl = Uri.parse('http://127.0.0.1:8000');

  HttpSidecarApi apiFor(Future<http.Response> Function(http.Request) handler) =>
      HttpSidecarApi(baseUrl: baseUrl, client: MockClient(handler));

  group('fetchMirrorSettings', () {
    test('parses valid mirror settings from GET /mirror/settings', () async {
      late http.Request sent;
      final api = apiFor((request) async {
        sent = request;
        return http.Response(
          jsonEncode({
            'display_id': 2,
            'quality': 'low',
            'audio': false,
            'phone_screen': 'off',
            'window_mode': 'fullscreen',
          }),
          200,
        );
      });

      final settings = await api.fetchMirrorSettings();

      expect(sent.method, 'GET');
      expect(sent.url.path, '/mirror/settings');
      expect(
        settings,
        const MirrorSettings(
          displayId: 2,
          quality: MirrorQuality.low,
          audio: false,
          phoneScreen: PhoneScreen.off,
          windowMode: WindowMode.fullscreen,
        ),
      );
    });

    for (final (name, body) in [
      ('not json', 'broken'),
      ('missing fields', jsonEncode({'display_id': 0})),
      (
        'negative display_id',
        jsonEncode({
          'display_id': -1,
          'quality': 'balanced',
          'audio': true,
          'phone_screen': 'on',
          'window_mode': 'normal',
        }),
      ),
      (
        'unknown quality',
        jsonEncode({
          'display_id': 0,
          'quality': 'ultra',
          'audio': true,
          'phone_screen': 'on',
          'window_mode': 'normal',
        }),
      ),
      (
        'non-bool audio',
        jsonEncode({
          'display_id': 0,
          'quality': 'balanced',
          'audio': 'yes',
          'phone_screen': 'on',
          'window_mode': 'normal',
        }),
      ),
    ]) {
      test('maps malformed response ($name) to SidecarResponseException', () {
        final api = apiFor((_) async => http.Response(body, 200));
        expect(
          api.fetchMirrorSettings(),
          throwsA(isA<SidecarResponseException>()),
        );
      });
    }

    test('maps 503 detail to SidecarResponseException', () {
      final api = apiFor(
        (_) async =>
            http.Response(jsonEncode({'detail': 'storage unavailable'}), 503),
      );
      expect(
        api.fetchMirrorSettings(),
        throwsA(
          isA<SidecarResponseException>().having(
            (error) => error.message,
            'message',
            'storage unavailable',
          ),
        ),
      );
    });
  });

  group('runMirror', () {
    test('posts typed JSON to POST /mirror/run', () async {
      late http.Request sent;
      final api = apiFor((request) async {
        sent = request;
        return http.Response('', 202);
      });

      await api.runMirror(
        serial: '1A2B3C4D',
        settings: const MirrorSettings(
          displayId: 2,
          quality: MirrorQuality.best,
          audio: false,
          phoneScreen: PhoneScreen.off,
          windowMode: WindowMode.alwaysOnTop,
        ),
      );

      expect(sent.method, 'POST');
      expect(sent.url.path, '/mirror/run');
      expect(jsonDecode(sent.body), {
        'serial': '1A2B3C4D',
        'display_id': 2,
        'quality': 'best',
        'audio': false,
        'phone_screen': 'off',
        'window_mode': 'always_on_top',
      });
    });
  });

  group('fetchDexSettings', () {
    test('parses valid dex settings from GET /dex/settings', () async {
      late http.Request sent;
      final api = apiFor((request) async {
        sent = request;
        return http.Response(
          jsonEncode({
            'resolution': '2560x1440',
            'on_close': 'close',
            'audio': false,
            'window_mode': 'always_on_top',
          }),
          200,
        );
      });

      final settings = await api.fetchDexSettings();

      expect(sent.method, 'GET');
      expect(sent.url.path, '/dex/settings');
      expect(
        settings,
        const DexSettings(
          resolution: DexResolution.qhd,
          onClose: DexOnClose.close,
          audio: false,
          windowMode: WindowMode.alwaysOnTop,
        ),
      );
    });

    test('maps malformed dex settings to SidecarResponseException', () {
      final api = apiFor(
        (_) async => http.Response(
          jsonEncode({
            'resolution': '800x600',
            'on_close': 'move',
            'audio': true,
            'window_mode': 'normal',
          }),
          200,
        ),
      );
      expect(api.fetchDexSettings(), throwsA(isA<SidecarResponseException>()));
    });
  });

  group('runDex', () {
    test('posts typed JSON to POST /dex/run', () async {
      late http.Request sent;
      final api = apiFor((request) async {
        sent = request;
        return http.Response('', 202);
      });

      await api.runDex(
        serial: '1A2B3C4D',
        settings: const DexSettings(
          resolution: DexResolution.hd,
          onClose: DexOnClose.close,
          audio: false,
          windowMode: WindowMode.fullscreen,
        ),
      );

      expect(sent.method, 'POST');
      expect(sent.url.path, '/dex/run');
      expect(jsonDecode(sent.body), {
        'serial': '1A2B3C4D',
        'resolution': '1280x720',
        'on_close': 'close',
        'audio': false,
        'window_mode': 'fullscreen',
      });
    });
  });

  group('fetchDeviceDisplays', () {
    test(
      'parses active displays from GET /devices/{serial}/displays',
      () async {
        late http.Request sent;
        final api = apiFor((request) async {
          sent = request;
          return http.Response(
            jsonEncode({
              'displays': [
                {'id': 0, 'size': '1080x2400'},
                {'id': 2, 'size': '1280x720'},
                {'id': 5, 'size': null},
              ],
            }),
            200,
          );
        });

        final displays = await api.fetchDeviceDisplays('192.168.1.2:5555');

        expect(sent.method, 'GET');
        expect(sent.url.pathSegments, [
          'devices',
          '192.168.1.2:5555',
          'displays',
        ]);
        expect(displays, const [
          DeviceDisplay(id: 0, size: '1080x2400'),
          DeviceDisplay(id: 2, size: '1280x720'),
          DeviceDisplay(id: 5),
        ]);
        expect(displays[0].label, 'Main screen (1080x2400)');
        expect(displays[1].label, 'Screen 2 (1280x720)');
        expect(displays[2].label, 'Screen 5');
      },
    );

    for (final (name, body) in [
      ('empty list', jsonEncode({'displays': <Object>[]})),
      (
        'duplicate id',
        jsonEncode({
          'displays': [
            {'id': 0, 'size': '1080x2400'},
            {'id': 0, 'size': '1280x720'},
          ],
        }),
      ),
      (
        'negative id',
        jsonEncode({
          'displays': [
            {'id': -1, 'size': null},
          ],
        }),
      ),
      (
        'empty size string',
        jsonEncode({
          'displays': [
            {'id': 0, 'size': ''},
          ],
        }),
      ),
    ]) {
      test('maps malformed displays ($name) to SidecarResponseException', () {
        final api = apiFor((_) async => http.Response(body, 200));
        expect(
          api.fetchDeviceDisplays('1A2B3C4D'),
          throwsA(isA<SidecarResponseException>()),
        );
      });
    }
  });
}
