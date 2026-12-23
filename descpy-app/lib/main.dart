import 'package:descpy_app/app.dart';
import 'package:descpy_app/core/data/app_config.dart';
import 'package:descpy_app/di/dependencies.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  final config = await AppConfig.load();
  runApp(
    ProviderScope(
      // Show a failure at once; the user retries with the refresh button.
      retry: (_, _) => null,
      overrides: [appConfigProvider.overrideWithValue(config)],
      child: const DescpyApp(),
    ),
  );
}
