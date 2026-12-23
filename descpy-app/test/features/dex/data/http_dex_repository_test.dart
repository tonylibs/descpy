import 'dart:convert';

import 'package:descpy_app/core/data/sidecar_client.dart';
import 'package:descpy_app/core/domain/sidecar_exception.dart';
import 'package:descpy_app/core/domain/window_mode.dart';
import 'package:descpy_app/features/dex/data/http_dex_repository.dart';
import 'package:descpy_app/features/dex/domain/dex_settings.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

void main() {
  final baseUrl = Uri.parse('http://127.0.0.1:8000');

  HttpDexRepository apiFor(MockClientHandler handler) => HttpDexRepository(
    SidecarClient(baseUrl: baseUrl, client: MockClient(handler)),
  );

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
}
