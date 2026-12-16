import 'package:flutter_riverpod/flutter_riverpod.dart';

class AppConfig {
  const AppConfig({required this.sidecarBaseUrl});

  /// Reads `--dart-define` values given to `flutter run` or `flutter build`.
  factory AppConfig.fromEnvironment() {
    const baseUrl = String.fromEnvironment(
      'DESCPY_API_URL',
      defaultValue: 'http://127.0.0.1:8000',
    );
    return AppConfig(sidecarBaseUrl: Uri.parse(baseUrl));
  }

  final Uri sidecarBaseUrl;
}

final appConfigProvider = Provider<AppConfig>(
  (ref) => AppConfig.fromEnvironment(),
);
