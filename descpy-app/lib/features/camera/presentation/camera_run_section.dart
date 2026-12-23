import 'package:descpy_app/core/presentation/run_blocked_reason.dart';
import 'package:descpy_app/core/ui/launch_bar.dart';
import 'package:descpy_app/features/camera/presentation/bloc/camera_bloc.dart';
import 'package:descpy_app/features/camera/presentation/camera_unavailable_reason.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_bloc/flutter_bloc.dart';

/// The action that opens the camera, and what came of it.
class CameraRunSection extends StatelessWidget {
  const CameraRunSection({super.key});

  @override
  Widget build(BuildContext context) {
    final state = context.watch<CameraBloc>().state;
    final device = state.target.device;
    final blockedReason =
        runBlockedReason(state.target) ?? cameraUnavailableReason(device);
    final canRun = blockedReason == null && state.settings != null;
    return LaunchBar(
      featureName: 'Camera',
      actionText: 'Open camera',
      progressText: 'Opening camera…',
      successText: 'Camera was opened.',
      canRetry: true,
      canRun: canRun,
      statusText: canRun ? 'Camera on ${device?.name}' : blockedReason,
      launch: state.launch,
      onRun: () => context.read<CameraBloc>().add(const CameraRunRequested()),
    );
  }
}
