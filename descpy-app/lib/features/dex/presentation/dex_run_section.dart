import 'package:descpy_app/core/presentation/run_blocked_reason.dart';
import 'package:descpy_app/core/ui/launch_bar.dart';
import 'package:descpy_app/features/dex/presentation/bloc/dex_bloc.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_bloc/flutter_bloc.dart';

/// Run action and launch feedback for Dex.
class DexRunSection extends StatelessWidget {
  const DexRunSection({super.key});

  @override
  Widget build(BuildContext context) {
    final state = context.watch<DexBloc>().state;
    final device = state.target.device;
    final blockedReason = runBlockedReason(state.target);
    final canRun = blockedReason == null && state.settings != null;
    return LaunchBar(
      featureName: 'Dex',
      canRun: canRun,
      statusText: canRun ? 'Dex on ${device?.name}' : blockedReason,
      launch: state.launch,
      onRun: () => context.read<DexBloc>().add(const DexRunRequested()),
    );
  }
}
