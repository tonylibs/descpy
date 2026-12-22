import 'dart:io';

import 'package:descpy_app/core/config/app_config.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  group('who starts the sidecar', () {
    test('the app does in a release build', () {
      expect(
        AppConfig.startsSidecar(isWindowsRelease: true, apiUrl: ''),
        isTrue,
      );
    });

    test('nobody does in a debug or profile build', () {
      expect(
        AppConfig.startsSidecar(isWindowsRelease: false, apiUrl: ''),
        isFalse,
      );
    });

    test('nobody does when an address was given', () {
      expect(
        AppConfig.startsSidecar(
          isWindowsRelease: true,
          apiUrl: 'http://127.0.0.1:9000',
        ),
        isFalse,
      );
    });

    test(
      'nobody does in this test run, which uses the default address',
      () async {
        final config = await AppConfig.load();

        expect(config.sidecarLaunch, isNull);
        expect(config.sidecarBaseUrl, Uri.parse('http://127.0.0.1:8000'));
      },
    );
  });

  group('the bundled sidecar', () {
    final separator = Platform.pathSeparator;
    String path(List<String> parts) => parts.join(separator);

    AppConfig bundled(Map<String, String> environment) => AppConfig.bundled(
      appExecutable: path(['C:', 'my apps', 'descpy', 'descpy_app.exe']),
      environment: environment,
      port: 51234,
    );

    test('is next to the app and uses the given port', () {
      final config = bundled({});

      expect(config.sidecarBaseUrl, Uri.parse('http://127.0.0.1:51234'));
      expect(
        config.sidecarLaunch!.executable,
        path(['C:', 'my apps', 'descpy', 'sidecar', 'descpy-api.exe']),
      );
    });

    test("logs to the sidecar's data folder", () {
      final local = path(['C:', 'local']);
      final data = path(['D:', 'data']);

      expect(
        bundled({'LOCALAPPDATA': local}).sidecarLaunch!.logFolder,
        path([local, 'descpy', 'logs']),
      );
      expect(
        bundled({'LOCALAPPDATA': local, 'DESCPY_DATA_DIR': data})
            .sidecarLaunch!
            .logFolder,
        path([data, 'logs']),
      );
      // The sidecar ignores an empty value too.
      expect(
        bundled({'LOCALAPPDATA': local, 'DESCPY_DATA_DIR': ''})
            .sidecarLaunch!
            .logFolder,
        path([local, 'descpy', 'logs']),
      );
    });

    test('has no log without a known data folder', () {
      expect(bundled({}).sidecarLaunch!.logFolder, isNull);
    });
  });

  test('chooses a port that can be used', () async {
    final port = await chooseFreePort();

    final server = await ServerSocket.bind(InternetAddress.loopbackIPv4, port);
    addTearDown(server.close);
    expect(server.port, port);
  });
}
