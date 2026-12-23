import 'dart:async';

import 'package:descpy_app/core/application/device_monitor.dart';
import 'package:descpy_app/core/application/health_monitor.dart';
import 'package:descpy_app/core/application/watch_run_target.dart';
import 'package:descpy_app/core/domain/device.dart';
import 'package:descpy_app/core/domain/devices_state.dart';
import 'package:descpy_app/core/domain/health_report.dart';
import 'package:descpy_app/core/domain/health_state.dart';
import 'package:descpy_app/core/domain/run_target.dart';
import 'package:descpy_app/core/domain/sidecar_exception.dart';
import 'package:descpy_app/core/domain/sidecar_state.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../support/fake_app_sidecar.dart';
import '../../support/fake_sidecar_api.dart';

const offline = Device(name: 'Old', serial: 'OLD', state: DeviceState.offline);
const ready = HealthState(sidecar: SidecarRunning(), report: Healthy());

void main() {
  group('RunTarget', () {
    for (final (name, health) in const [
      ('before the first check', HealthState(sidecar: SidecarRunning())),
      (
        'while unhealthy',
        HealthState(
          sidecar: SidecarRunning(),
          report: Unhealthy(reason: 'r', hint: 'h'),
        ),
      ),
      (
        'after a failed check',
        HealthState(
          sidecar: SidecarRunning(),
          error: SidecarUnreachableException(),
        ),
      ),
    ]) {
      test('has no device $name, whatever is attached', () {
        expect(
          RunTarget.of(health, const DevicesState(devices: [pixel, galaxy])),
          const RunTarget(),
        );
      });
    }

    for (final (name, devices, device, mustSelect)
        in const <(String, DevicesState, Device?, bool)>[
          ('nothing is known yet', DevicesState(isLoading: true), null, false),
          ('no device is ready', DevicesState(devices: [offline]), null, false),
          (
            'one is ready',
            DevicesState(devices: [offline, pixel]),
            pixel,
            false,
          ),
          (
            'several are ready',
            DevicesState(devices: [pixel, galaxy]),
            null,
            true,
          ),
          (
            'one of several is selected',
            DevicesState(devices: [pixel, galaxy], selectedSerial: 'R5CT1234'),
            galaxy,
            false,
          ),
        ]) {
      test('while healthy when $name', () {
        expect(
          RunTarget.of(ready, devices),
          RunTarget(
            isHealthy: true,
            canMirror: true,
            device: device,
            mustSelect: mustSelect,
          ),
        );
      });
    }

    test('keeps the device but blocks actions during a restart', () {
      const restarting = HealthState(
        sidecar: SidecarRestarting(),
        report: Healthy(),
      );
      expect(
        RunTarget.of(restarting, const DevicesState(devices: [pixel])),
        const RunTarget(isHealthy: true, device: pixel),
      );
    });
  });

  test('streams the current target, then changes without repeats', () async {
    final api = FakeSidecarApi()..healthGate = Completer();
    final sidecar = FakeSidecar(const SidecarRunning());
    final health = HealthMonitor(api, sidecar);
    final devices = DeviceMonitor(api);
    addTearDown(health.dispose);
    addTearDown(devices.dispose);
    final seen = <RunTarget>[];
    final subscription = watchRunTarget(health, devices).listen(seen.add);
    await pumpEventQueue();
    api.healthGate!.complete();
    await pumpEventQueue();
    devices.follow();
    await pumpEventQueue();
    // Neither changes where something can run.
    health.check();
    api.watch.push(const [pixel, offline]);
    await pumpEventQueue();
    sidecar.become(const SidecarRestarting());
    await pumpEventQueue();

    expect(seen, const [
      RunTarget(),
      RunTarget(isHealthy: true, canMirror: true),
      RunTarget(isHealthy: true, canMirror: true, device: pixel),
      RunTarget(isHealthy: true, device: pixel),
    ]);
    expect(currentRunTarget(health, devices), seen.last);

    await subscription.cancel();
    devices.stop();
    await pumpEventQueue();
    expect(seen, hasLength(4));
  });
}
