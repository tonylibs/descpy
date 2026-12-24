import 'package:descpy_app/features/dex/domain/dex_draft.dart';
import 'package:descpy_app/features/dex/domain/dex_settings.dart';
import 'package:descpy_app/features/dex/presentation/bloc/dex_bloc.dart';

import '../../../../support/settings_bloc_cases.dart';

void main() {
  testSettingsBloc(
    SettingsFeature<DexEvent, DexState>(
      create: (api, monitors) => DexBloc(
        repository: api,
        health: monitors.health,
        devices: monitors.devices,
      ),
      opened: const DexOpened(),
      closed: const DexClosed(),
      settingsRequested: const DexSettingsRequested(),
      edited: const DexEdited(DexDraft(audio: false)),
      runRequested: const DexRunRequested(),
      view: (state) => (
        status: state.settingsStatus,
        settings: state.settings,
        launch: state.launch,
      ),
      saved: const DexSettings(),
      withEdit: const DexSettings(audio: false),
      settingsCalls: (api) => api.dexSettingsCalls,
      setSettingsGate: (api, gate) => api.dexSettingsGate = gate,
      setSettingsError: (api, error) => api.dexSettingsError = error,
      runs: (api) => [
        for (final run in api.dexRuns) (run.serial, run.settings),
      ],
      setRunGate: (api, gate) => api.dexRunGate = gate,
      setRunError: (api, error) => api.dexRunError = error,
    ),
  );
}
