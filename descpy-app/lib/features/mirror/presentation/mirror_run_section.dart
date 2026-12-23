import 'package:descpy_app/core/presentation/run_blocked_reason.dart';
import 'package:descpy_app/core/ui/launch_bar.dart';
import 'package:descpy_app/features/mirror/presentation/bloc/mirror_bloc.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_bloc/flutter_bloc.dart';

/// Run action and launch feedback for Mirror.
class MirrorRunSection extends StatelessWidget {
  const MirrorRunSection({super.key});

  @override
  Widget build(BuildContext context) {
    final state = context.watch<MirrorBloc>().state;
    final device = state.target.device;
    final blockedReason = runBlockedReason(state.target);
    final canRun = blockedReason == null && state.settings != null;
    return LaunchBar(
      featureName: 'Mirror',
      canRun: canRun,
      statusText: canRun ? 'Mirror on ${device?.name}' : blockedReason,
      launch: state.launch,
      onRun: () => context.read<MirrorBloc>().add(const MirrorRunRequested()),
    );
  }
}
