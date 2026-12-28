import 'package:descpy_app/app_mode.dart';
import 'package:descpy_app/core/presentation/bloc/devices_bloc.dart';
import 'package:descpy_app/core/presentation/bloc/health_bloc.dart';
import 'package:descpy_app/di/dependencies.dart';
import 'package:descpy_app/features/apps/presentation/bloc/app_filter_cubit.dart';
import 'package:descpy_app/features/apps/presentation/bloc/apps_bloc.dart';
import 'package:descpy_app/features/apps/presentation/bloc/templates_bloc.dart';
import 'package:descpy_app/features/audio/presentation/bloc/audio_bloc.dart';
import 'package:descpy_app/features/camera/presentation/bloc/camera_bloc.dart';
import 'package:descpy_app/features/dex/presentation/bloc/dex_bloc.dart';
import 'package:descpy_app/features/mirror/presentation/bloc/mirror_bloc.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

/// Creates the blocs of the page from the injected dependencies. They live as long
/// as the page.
class AppBlocs extends ConsumerWidget {
  const AppBlocs({required this.child, super.key});

  final Widget child;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return MultiBlocProvider(
      providers: [
        BlocProvider(
          // At once, because this also starts the app's own sidecar.
          lazy: false,
          create: (_) =>
              HealthBloc(ref.read(healthMonitorProvider))
                ..add(const HealthStarted()),
        ),
        BlocProvider(
          lazy: false,
          create: (_) => DevicesBloc(
            health: ref.read(healthMonitorProvider),
            devices: ref.read(deviceMonitorProvider),
          )..add(const DevicesStarted()),
        ),
        // Created once their mode is opened.
        BlocProvider(
          create: (_) => MirrorBloc(
            repository: ref.read(mirrorRepositoryProvider),
            health: ref.read(healthMonitorProvider),
            devices: ref.read(deviceMonitorProvider),
          ),
        ),
        BlocProvider(
          create: (_) => DexBloc(
            repository: ref.read(dexRepositoryProvider),
            health: ref.read(healthMonitorProvider),
            devices: ref.read(deviceMonitorProvider),
          ),
        ),
        BlocProvider(
          create: (_) => CameraBloc(
            repository: ref.read(cameraRepositoryProvider),
            health: ref.read(healthMonitorProvider),
            devices: ref.read(deviceMonitorProvider),
          ),
        ),
        BlocProvider(
          create: (_) => AppsBloc(
            repository: ref.read(appsRepositoryProvider),
            health: ref.read(healthMonitorProvider),
            devices: ref.read(deviceMonitorProvider),
          ),
        ),
        BlocProvider(
          create: (_) => TemplatesBloc(
            repository: ref.read(templatesRepositoryProvider),
            health: ref.read(healthMonitorProvider),
          ),
        ),
        BlocProvider(
          create: (_) => AudioBloc(
            repository: ref.read(audioRepositoryProvider),
            health: ref.read(healthMonitorProvider),
            devices: ref.read(deviceMonitorProvider),
          ),
        ),
        BlocProvider(create: (_) => AppFilterCubit()),
        BlocProvider(create: (_) => AppModeCubit()),
      ],
      child: child,
    );
  }
}
