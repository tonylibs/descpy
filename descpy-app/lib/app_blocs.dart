import 'package:descpy_app/core/presentation/bloc/devices_bloc.dart';
import 'package:descpy_app/core/presentation/bloc/health_bloc.dart';
import 'package:descpy_app/di/dependencies.dart';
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
      ],
      child: child,
    );
  }
}
