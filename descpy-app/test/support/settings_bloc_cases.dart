import 'dart:async';

import 'package:descpy_app/core/domain/health_report.dart';
import 'package:descpy_app/core/domain/sidecar_exception.dart';
import 'package:descpy_app/core/domain/sidecar_state.dart';
import 'package:descpy_app/core/presentation/launch_status.dart';
import 'package:descpy_app/core/presentation/load_status.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:flutter_test/flutter_test.dart';

import 'fake_sidecar_api.dart';
import 'monitors.dart';
import 'reported_errors.dart';

const _failure = SidecarResponseException('It broke.');
const _unhealthy = Unhealthy(reason: 'r', hint: 'h');

/// How to reach the parts that Mirror, Dex and Camera have in common.
class SettingsFeature<Event, State> {
  const SettingsFeature({
    required this.create,
    required this.opened,
    required this.closed,
    required this.settingsRequested,
    required this.edited,
    required this.runRequested,
    required this.view,
    required this.saved,
    required this.withEdit,
    required this.settingsCalls,
    required this.setSettingsGate,
    required this.setSettingsError,
    required this.runs,
    required this.setRunGate,
    required this.setRunError,
  });

  final Bloc<Event, State> Function(FakeSidecarApi api, Monitors monitors)
  create;
  final Event opened;
  final Event closed;
  final Event settingsRequested;
  final Event edited;
  final Event runRequested;
  final ({LoadStatus status, Object? settings, LaunchStatus? launch}) Function(
    State state,
  )
  view;

  /// The saved settings, and those with the change of [edited].
  final Object saved;
  final Object withEdit;

  final int Function(FakeSidecarApi api) settingsCalls;
  final void Function(FakeSidecarApi api, Completer<void>? gate)
  setSettingsGate;
  final void Function(FakeSidecarApi api, Exception? error) setSettingsError;

  /// Serial and settings of every launch.
  final List<(String, Object)> Function(FakeSidecarApi api) runs;
  final void Function(FakeSidecarApi api, Completer<void>? gate) setRunGate;
  final void Function(FakeSidecarApi api, Exception? error) setRunError;
}

/// Tests that saved settings load and launches end as in every such feature.
void testSettingsBloc<Event, State>(SettingsFeature<Event, State> feature) {
  late FakeSidecarApi api;
  late Monitors monitors;
  late Bloc<Event, State> bloc;
  late List<Object> errors;

  ({LoadStatus status, Object? settings, LaunchStatus? launch}) view() =>
      feature.view(bloc.state);

  Future<void> send(Event event) {
    bloc.add(event);
    return pumpEventQueue();
  }

  Future<void> become(HealthReport health) {
    api.health = health;
    monitors.health.check();
    return pumpEventQueue();
  }

  setUp(() async {
    errors = reportedErrors();
    api = FakeSidecarApi();
    monitors = Monitors(api);
    addTearDown(monitors.close);
    bloc = feature.create(api, monitors);
    addTearDown(bloc.close);
    await pumpEventQueue();
  });

  group('the saved settings', () {
    test('load only once the mode is opened', () async {
      expect(feature.settingsCalls(api), 0);
      expect(view().settings, isNull);

      final gate = Completer<void>();
      feature.setSettingsGate(api, gate);
      await send(feature.opened);
      expect(view().status, LoadStatus.loading);

      gate.complete();
      await pumpEventQueue();
      expect(view().status, LoadStatus.loaded);
      expect(view().settings, feature.saved);
      expect(api.healthCalls, 1);
    });

    test('wait until descpy is healthy', () async {
      await become(_unhealthy);
      await send(feature.opened);
      expect(feature.settingsCalls(api), 0);

      await become(const Healthy());
      expect(view().settings, feature.saved);
    });

    test('check health when they fail, and can be loaded again', () async {
      feature.setSettingsError(api, _failure);
      await send(feature.opened);
      expect(view().status, LoadStatus.failed);
      expect(view().settings, isNull);
      expect(api.healthCalls, 2);

      feature.setSettingsError(api, null);
      await send(feature.settingsRequested);
      expect(view().status, LoadStatus.loaded);
      expect(errors, isEmpty);
    });

    test('report an unexpected error', () async {
      feature.setSettingsError(api, const FormatException('odd'));
      await send(feature.opened);

      expect(view().status, LoadStatus.failed);
      expect(errors, [isA<FormatException>()]);
    });

    test('are dropped on closing and loaded again on opening', () async {
      await send(feature.opened);
      await send(feature.closed);
      expect(view().status, LoadStatus.none);
      expect(view().settings, isNull);

      await send(feature.opened);
      expect(view().settings, feature.saved);
      expect(feature.settingsCalls(api), 2);
    });

    test('are ignored when they arrive or fail after closing', () async {
      for (final error in [null, _failure]) {
        final gate = Completer<void>();
        feature
          ..setSettingsGate(api, gate)
          ..setSettingsError(api, error);
        await send(feature.opened);
        await send(feature.closed);
        gate.complete();
        await pumpEventQueue();

        expect(view().status, LoadStatus.none);
        expect(view().settings, isNull);
        expect(api.healthCalls, 1);
      }
    });

    test('load again once healthy again', () async {
      await send(feature.opened);
      await become(_unhealthy);
      expect(view().settings, isNull);

      await become(const Healthy());
      expect(view().settings, feature.saved);
      expect(feature.settingsCalls(api), 2);
    });

    test('stay during a restart', () async {
      await send(feature.opened);
      monitors.sidecar.become(const SidecarRestarting());
      await pumpEventQueue();
      expect(view().settings, feature.saved);

      monitors.sidecar.become(const SidecarRunning());
      await pumpEventQueue();
      expect(view().settings, feature.saved);
      expect(feature.settingsCalls(api), 1);
    });
  });

  test(
    'an edit applies over the saved settings and outlives closing',
    () async {
      await send(feature.opened);
      await send(feature.edited);
      expect(view().settings, feature.withEdit);

      await send(feature.closed);
      await become(_unhealthy);
      await become(const Healthy());
      await send(feature.opened);
      expect(view().settings, feature.withEdit);
    },
  );

  group('a launch', () {
    test('uses the target device and the edited settings', () async {
      final gate = Completer<void>();
      feature.setRunGate(api, gate);
      await send(feature.opened);
      await send(feature.edited);
      await send(feature.runRequested);
      expect(feature.runs(api), [(pixel.serial, feature.withEdit)]);
      expect(view().launch, const LaunchRunning());

      gate.complete();
      await pumpEventQueue();
      expect(view().launch, const LaunchSucceeded());
      expect(api.healthCalls, 1);
    });

    test('starts once for two quick events', () async {
      feature.setRunGate(api, Completer());
      await send(feature.opened);
      bloc
        ..add(feature.runRequested)
        ..add(feature.runRequested);
      await pumpEventQueue();
      expect(feature.runs(api), hasLength(1));
    });

    test('checks health when it fails, and can be repeated', () async {
      feature.setRunError(api, _failure);
      await send(feature.opened);
      await send(feature.runRequested);
      expect(view().launch, const LaunchFailed('It broke.'));
      expect(api.healthCalls, 2);
      expect(errors, isEmpty);

      feature.setRunError(api, null);
      await send(feature.runRequested);
      expect(view().launch, const LaunchSucceeded());
    });

    test('shows and reports an unexpected error', () async {
      feature.setRunError(api, const FormatException('odd'));
      await send(feature.opened);
      await send(feature.runRequested);

      expect(
        view().launch,
        const LaunchFailed('unexpected error: FormatException: odd'),
      );
      expect(errors, [isA<FormatException>()]);
    });

    test('is impossible without settings, a device or readiness', () async {
      await send(feature.runRequested);
      feature.setSettingsError(api, _failure);
      await send(feature.opened);
      await send(feature.runRequested);

      feature.setSettingsError(api, null);
      await send(feature.settingsRequested);
      monitors.sidecar.become(const SidecarRestarting());
      await pumpEventQueue();
      await send(feature.runRequested);

      monitors.sidecar.become(const SidecarRunning());
      api.watch.push(const [pixel, galaxy]);
      await pumpEventQueue();
      await send(feature.runRequested);

      expect(feature.runs(api), isEmpty);
      expect(view().launch, isNull);
    });

    for (final (name, change) in <(String, void Function())>[
      ('closing', () => bloc.add(feature.closed)),
      ('a change of device', () => api.watch.push(const [galaxy])),
      (
        'losing readiness',
        () => monitors.sidecar.become(const SidecarRestarting()),
      ),
    ]) {
      test('that ended is forgotten after $name', () async {
        await send(feature.opened);
        await send(feature.runRequested);
        change();
        await pumpEventQueue();
        expect(view().launch, isNull);
      });

      test('that fails after $name is ignored', () async {
        final gate = Completer<void>();
        feature
          ..setRunGate(api, gate)
          ..setRunError(api, _failure);
        await send(feature.opened);
        await send(feature.runRequested);
        change();
        await pumpEventQueue();
        gate.complete();
        await pumpEventQueue();

        expect(view().launch, isNull);
        expect(api.healthCalls, 1);
      });
    }

    test('on a new device is not blocked by one on the old', () async {
      final oldGate = Completer<void>();
      final newGate = Completer<void>();
      feature.setRunGate(api, oldGate);
      await send(feature.opened);
      await send(feature.runRequested);
      api.watch.push(const [galaxy]);
      await pumpEventQueue();
      feature.setRunGate(api, newGate);
      await send(feature.runRequested);
      expect(feature.runs(api).map((run) => run.$1), [
        pixel.serial,
        galaxy.serial,
      ]);

      oldGate.complete();
      await pumpEventQueue();
      expect(view().launch, const LaunchRunning());

      newGate.complete();
      await pumpEventQueue();
      expect(view().launch, const LaunchSucceeded());
    });
  });
}
