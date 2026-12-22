import 'dart:io';

import 'package:flutter/foundation.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

/// How the app starts a sidecar of its own.
@immutable
class SidecarLaunch {
  const SidecarLaunch({
    required this.executable,
    this.arguments = const [],
    this.logFolder,
  });

  final String executable;

  /// Passed before the host and port.
  final List<String> arguments;

  /// Where its output is kept, or null to keep none.
  final String? logFolder;
}

class AppConfig {
  const AppConfig({required this.sidecarBaseUrl, this.sidecarLaunch});

  /// Reads `--dart-define` values given to `flutter run` or `flutter build`.
  factory AppConfig.fromEnvironment() => AppConfig(
    sidecarBaseUrl: Uri.parse(_apiUrl.isEmpty ? _developmentUrl : _apiUrl),
  );

  /// A release: the sidecar is in the folder of the app, on a port of its own.
  factory AppConfig.bundled({
    required String appExecutable,
    required Map<String, String> environment,
    required int port,
  }) {
    final folder = File(appExecutable).parent.path;
    return AppConfig(
      sidecarBaseUrl: Uri(scheme: 'http', host: '127.0.0.1', port: port),
      sidecarLaunch: SidecarLaunch(
        executable: _join([folder, 'sidecar', 'descpy-api.exe']),
        logFolder: _logFolder(environment),
      ),
    );
  }

  /// The configuration for this build. Call it once, before the app runs.
  static Future<AppConfig> load() async {
    final isOwner = startsSidecar(
      isWindowsRelease: kReleaseMode && Platform.isWindows,
      apiUrl: _apiUrl,
    );
    if (!isOwner) return AppConfig.fromEnvironment();
    return AppConfig.bundled(
      appExecutable: Platform.resolvedExecutable,
      environment: Platform.environment,
      port: await chooseFreePort(),
    );
  }

  /// Developers start the sidecar by hand, so that they can debug and reload it.
  @visibleForTesting
  static bool startsSidecar({
    required bool isWindowsRelease,
    required String apiUrl,
  }) => isWindowsRelease && apiUrl.isEmpty;

  static const _apiUrl = String.fromEnvironment('DESCPY_API_URL');
  static const _developmentUrl = 'http://127.0.0.1:8000';

  /// Never changes while the app runs, so a restarted sidecar keeps its address.
  final Uri sidecarBaseUrl;

  /// The sidecar that the app starts, or null if someone else starts it.
  final SidecarLaunch? sidecarLaunch;

  /// Inside the sidecar's own data folder; see `config.py` in descpy-api.
  static String? _logFolder(Map<String, String> environment) {
    final dataFolder = environment['DESCPY_DATA_DIR'] ?? '';
    if (dataFolder.isNotEmpty) return _join([dataFolder, 'logs']);
    final localFolder = environment['LOCALAPPDATA'] ?? '';
    return localFolder.isEmpty ? null : _join([localFolder, 'descpy', 'logs']);
  }

  static String _join(List<String> parts) => parts.join(Platform.pathSeparator);
}

/// Finds a port on 127.0.0.1 that nothing uses now.
@visibleForTesting
Future<int> chooseFreePort() async {
  final socket = await ServerSocket.bind(InternetAddress.loopbackIPv4, 0);
  final port = socket.port;
  await socket.close();
  return port;
}

/// Overridden in `main` with the result of [AppConfig.load].
final appConfigProvider = Provider<AppConfig>(
  (ref) => AppConfig.fromEnvironment(),
);
