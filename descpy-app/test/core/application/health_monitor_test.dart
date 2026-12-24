import 'dart:async';

import 'package:descpy_app/core/application/health_monitor.dart';
import 'package:descpy_app/core/data/sidecar/external_sidecar.dart';
import 'package:descpy_app/core/domain/health_report.dart';
import 'package:descpy_app/core/domain/sidecar.dart';
import 'package:descpy_app/core/domain/sidecar_exception.dart';
import 'package:descpy_app/core/domain/sidecar_state.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../support/fake_app_sidecar.dart';
import '../../support/fake_sidecar_api.dart';

const unhealthy = Unhealthy(reason: 'r', hint: 'h');
const unusable = SidecarResponseException('HTTP 500');

HealthMonitor monitorOf(
  FakeSidecarApi api, {
  Sidecar sidecar = const ExternalSidecar(),
}) {
  final monitor = HealthMonitor(api, sidecar);
  addTearDown(monitor.dispose);
  return monitor;
}

void main() {
  test('cannot mirror until the first check has finished', () async {
    final api = FakeSidecarApi()..healthGate = Completer();
    final monitor = monitorOf(api);

    expect(monitor.state.canMirror, isFalse);
    expect(monitor.state.isFirstCheck, isTrue);
    expect(monitor.state.isChecking, isTrue);

    api.healthGate!.complete();
    await pumpEventQueue();
    expect(monitor.state.canMirror, isTrue);
    expect(monitor.state.isFirstCheck, isFalse);
    expect(monitor.state.isChecking, isFalse);
  });

  test('cannot mirror while unhealthy', () async {
    final monitor = monitorOf(FakeSidecarApi(health: unhealthy));
    await pumpEventQueue();

    expect(monitor.state.report, unhealthy);
    expect(monitor.state.canMirror, isFalse);
  });

  test('cannot mirror when a check fails after an earlier success', () async {
    final api = FakeSidecarApi();
    final monitor = monitorOf(api);
    await pumpEventQueue();
    expect(monitor.state.canMirror, isTrue);

    api.healthError = const SidecarUnreachableException();
    monitor.check();
    await pumpEventQueue();

    expect(monitor.state.canMirror, isFalse);
    expect(monitor.state.report, isNull);
  });

  test('a requested check keeps the last error until it ends', () async {
    final api = FakeSidecarApi(healthError: unusable);
    final monitor = monitorOf(api);
    await pumpEventQueue();

    api
      ..healthError = null
      ..healthGate = Completer();
    monitor.check();
    await pumpEventQueue();
    expect(monitor.state.error, unusable);
    expect(monitor.state.isChecking, isTrue);
    expect(monitor.state.isHealthy, isFalse);

    api.healthGate!.complete();
    await pumpEventQueue();
    expect(monitor.state.error, isNull);
    expect(monitor.state.isHealthy, isTrue);
  });

  test('only the newest check counts', () async {
    final api = FakeSidecarApi()..healthGate = Completer();
    final slowGate = api.healthGate!;
    final monitor = monitorOf(api);

    api
      ..healthGate = null
      ..health = unhealthy;
    monitor.check();
    await pumpEventQueue();
    expect(monitor.state.report, unhealthy);

    api.health = const Healthy();
    slowGate.complete();
    await pumpEventQueue();
    expect(api.healthCalls, 2);
    expect(monitor.state.report, unhealthy);
  });

  test('keeps an unexpected error with its stack trace', () async {
    final monitor = monitorOf(
      FakeSidecarApi(healthError: const FormatException('odd')),
    );
    await pumpEventQueue();

    expect(monitor.state.error, isA<FormatException>());
    expect(monitor.state.stackTrace, isNotNull);
    expect(monitor.state.isHealthy, isFalse);
  });

  test('says nothing more once disposed', () async {
    final api = FakeSidecarApi()..healthGate = Completer();
    final monitor = monitorOf(api);
    final states = monitor.states.toList();
    await pumpEventQueue();

    monitor.dispose();
    api.healthGate!.complete();

    expect(await states, hasLength(1));
  });

  group("with the app's own sidecar", () {
    test('health is not asked for before the sidecar runs', () async {
      final api = FakeSidecarApi();
      final sidecar = FakeSidecar();
      final monitor = monitorOf(api, sidecar: sidecar);
      monitor.check();
      await pumpEventQueue();

      expect(api.healthCalls, 0);
      expect(monitor.state.canMirror, isFalse);
      expect(monitor.state.isChecking, isTrue);

      sidecar.become(const SidecarRunning());
      await pumpEventQueue();

      expect(api.healthCalls, 1);
      expect(monitor.state.canMirror, isTrue);
    });

    test('a restart blocks actions but keeps the last health', () async {
      final api = FakeSidecarApi();
      final sidecar = FakeSidecar(const SidecarRunning());
      final monitor = monitorOf(api, sidecar: sidecar);
      await pumpEventQueue();

      sidecar.become(const SidecarRestarting());
      await pumpEventQueue();
      expect(monitor.state.isHealthy, isTrue);
      expect(monitor.state.canMirror, isFalse);
      expect(monitor.state.isChecking, isTrue);
      expect(api.healthCalls, 1);

      // What is wrong now may differ from before.
      api.health = unhealthy;
      sidecar.become(const SidecarRunning());
      await pumpEventQueue();
      expect(api.healthCalls, 2);
      expect(monitor.state.isHealthy, isFalse);
      expect(monitor.state.canMirror, isFalse);
    });

    test('an answer from before a restart is dropped', () async {
      final api = FakeSidecarApi()..healthGate = Completer();
      final sidecar = FakeSidecar(const SidecarRunning());
      final monitor = monitorOf(api, sidecar: sidecar);

      sidecar.become(const SidecarRestarting());
      await pumpEventQueue();
      api.healthGate!.complete();
      await pumpEventQueue();

      expect(monitor.state.report, isNull);
      expect(monitor.state.isChecking, isTrue);
    });

    test('a failed sidecar counts as unreachable', () async {
      final api = FakeSidecarApi();
      final sidecar = FakeSidecar(const SidecarRunning());
      final monitor = monitorOf(api, sidecar: sidecar);
      await pumpEventQueue();

      sidecar.become(const SidecarFailed(SidecarFailure.keptStopping));
      await pumpEventQueue();

      expect(monitor.state.error, isA<SidecarUnreachableException>());
      expect(monitor.state.canMirror, isFalse);
      expect(monitor.state.isChecking, isFalse);
      expect(api.healthCalls, 1);
    });

    test('starting again clears the error, but is no first check', () async {
      final api = FakeSidecarApi(
        healthError: const SidecarUnreachableException(),
      );
      final sidecar = FakeSidecar(const SidecarRunning());
      final monitor = monitorOf(api, sidecar: sidecar);
      await pumpEventQueue();
      expect(monitor.state.error, isNotNull);

      monitor.startSidecarAgain();
      await pumpEventQueue();
      expect(sidecar.countStartsAgain(), 1);
      expect(monitor.state.sidecar, isA<SidecarStarting>());
      expect(monitor.state.error, isNull);
      expect(monitor.state.isFirstCheck, isFalse);
      // The one that was replaced is not asked again.
      expect(api.healthCalls, 1);

      api.healthError = null;
      sidecar.become(const SidecarRunning());
      await pumpEventQueue();
      expect(monitor.state.isHealthy, isTrue);
    });
  });
}
