import 'package:descpy_app/features/camera/domain/camera_draft.dart';
import 'package:descpy_app/features/camera/domain/camera_settings.dart';
import 'package:descpy_app/features/camera/presentation/bloc/camera_bloc.dart';

import '../../../../support/settings_bloc_cases.dart';

void main() {
  testSettingsBloc(
    SettingsFeature<CameraEvent, CameraState>(
      create: (api, monitors) => CameraBloc(
        repository: api,
        health: monitors.health,
        devices: monitors.devices,
      ),
      opened: const CameraOpened(),
      closed: const CameraClosed(),
      settingsRequested: const CameraSettingsRequested(),
      edited: const CameraEdited(CameraDraft(facing: CameraFacing.front)),
      runRequested: const CameraRunRequested(),
      view: (state) => (
        status: state.settingsStatus,
        settings: state.settings,
        launch: state.launch,
      ),
      saved: const CameraSettings(),
      withEdit: const CameraSettings(facing: CameraFacing.front),
      settingsCalls: (api) => api.cameraSettingsCalls,
      setSettingsGate: (api, gate) => api.cameraSettingsGate = gate,
      setSettingsError: (api, error) => api.cameraSettingsError = error,
      runs: (api) => [
        for (final run in api.cameraRuns) (run.serial, run.settings),
      ],
      setRunGate: (api, gate) => api.cameraRunGate = gate,
      setRunError: (api, error) => api.cameraRunError = error,
    ),
  );
}
