import 'dart:async';

import 'package:descpy_app/core/domain/sidecar_exception.dart';
import 'package:descpy_app/core/presentation/load_status.dart';
import 'package:descpy_app/features/mirror/domain/device_display.dart';
import 'package:descpy_app/features/mirror/domain/mirror_draft.dart';
import 'package:descpy_app/features/mirror/domain/mirror_settings.dart';
import 'package:descpy_app/features/mirror/presentation/bloc/mirror_bloc.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../../../support/fake_sidecar_api.dart';
import '../../../../support/monitors.dart';
import '../../../../support/settings_bloc_cases.dart';

void main() {
  testSettingsBloc(
    SettingsFeature<MirrorEvent, MirrorState>(
      create: (api, monitors) => MirrorBloc(
        repository: api,
        health: monitors.health,
        devices: monitors.devices,
      ),
      opened: const MirrorOpened(),
      closed: const MirrorClosed(),
      settingsRequested: const MirrorSettingsRequested(),
      edited: const MirrorEdited(MirrorDraft(audio: false)),
      runRequested: const MirrorRunRequested(),
      view: (state) => (
        status: state.settingsStatus,
        settings: state.settings,
        launch: state.launch,
      ),
      saved: const MirrorSettings(),
      withEdit: const MirrorSettings(audio: false),
      settingsCalls: (api) => api.mirrorSettingsCalls,
      setSettingsGate: (api, gate) => api.mirrorSettingsGate = gate,
      setSettingsError: (api, error) => api.mirrorSettingsError = error,
      runs: (api) => [
        for (final run in api.mirrorRuns) (run.serial, run.settings),
      ],
      setRunGate: (api, gate) => api.mirrorRunGate = gate,
      setRunError: (api, error) => api.mirrorRunError = error,
    ),
  );

  group('the screens', () {
    late FakeSidecarApi api;
    late MirrorBloc bloc;

    setUp(() async {
      api = FakeSidecarApi(
        displays: {
          pixel.serial: const [mainDisplay, secondDisplay],
        },
      );
      final monitors = Monitors(api);
      addTearDown(monitors.close);
      bloc = MirrorBloc(
        repository: api,
        health: monitors.health,
        devices: monitors.devices,
      );
      addTearDown(bloc.close);
      await pumpEventQueue();
    });

    Future<void> send(MirrorEvent event) {
      bloc.add(event);
      return pumpEventQueue();
    }

    test('are only the main one until those of the device load', () async {
      final gate = api.displaysGates[pixel.serial] = Completer();
      await send(const MirrorOpened());
      expect(bloc.state.displaysStatus, LoadStatus.loading);
      expect(bloc.state.displays, const [DeviceDisplay.main]);

      gate.complete();
      await pumpEventQueue();
      expect(bloc.state.displaysStatus, LoadStatus.loaded);
      expect(bloc.state.displays, const [mainDisplay, secondDisplay]);
      expect(api.displaysCalls, [pixel.serial]);
    });

    test('a chosen one is used only while the device has it', () async {
      await send(const MirrorOpened());
      await send(MirrorEdited(MirrorDraft(displayId: secondDisplay.id)));
      expect(bloc.state.settings?.displayId, secondDisplay.id);

      api.watch.push(const [galaxy]);
      await pumpEventQueue();
      expect(api.displaysCalls, [pixel.serial, galaxy.serial]);
      expect(bloc.state.displays, const [DeviceDisplay.main]);
      expect(bloc.state.settings?.displayId, DeviceDisplay.main.id);

      api.watch.push(const [pixel]);
      await pumpEventQueue();
      expect(bloc.state.settings?.displayId, secondDisplay.id);
    });

    test('stay while they are requested again', () async {
      await send(const MirrorOpened());
      final gate = api.displaysGates[pixel.serial] = Completer();
      await send(const MirrorDisplaysRequested());
      expect(bloc.state.displaysStatus, LoadStatus.loading);
      expect(bloc.state.displays, const [mainDisplay, secondDisplay]);

      gate.complete();
      await pumpEventQueue();
      expect(bloc.state.displaysStatus, LoadStatus.loaded);
    });

    test('fall back to the main one when they fail to load', () async {
      await send(const MirrorOpened());
      await send(MirrorEdited(MirrorDraft(displayId: secondDisplay.id)));
      api.displaysError = const SidecarResponseException('no');
      await send(const MirrorDisplaysRequested());

      expect(bloc.state.displaysStatus, LoadStatus.failed);
      expect(bloc.state.displays, const [DeviceDisplay.main]);
      expect(bloc.state.settings?.displayId, DeviceDisplay.main.id);
      expect(api.healthCalls, 2);
    });

    test('of a device that is gone are ignored', () async {
      final gate = api.displaysGates[pixel.serial] = Completer();
      await send(const MirrorOpened());
      api.watch.push(const []);
      await pumpEventQueue();
      gate.complete();
      await pumpEventQueue();

      expect(bloc.state.displaysStatus, LoadStatus.none);
      expect(bloc.state.displays, const [DeviceDisplay.main]);
    });

    test('are not requested without a device', () async {
      api.watch.push(const [pixel, galaxy]);
      await pumpEventQueue();
      await send(const MirrorOpened());
      await send(const MirrorDisplaysRequested());

      expect(api.displaysCalls, isEmpty);
    });
  });
}
