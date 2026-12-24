import 'package:descpy_app/app.dart';
import 'package:descpy_app/core/data/app_config.dart';
import 'package:descpy_app/core/presentation/app_bloc_observer.dart';
import 'package:descpy_app/di/dependencies.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  Bloc.observer = const AppBlocObserver();
  final config = await AppConfig.load();
  runApp(
    ProviderScope(
      retry: (_, _) => null,
      overrides: [appConfigProvider.overrideWithValue(config)],
      child: const DescpyApp(),
    ),
  );
}
