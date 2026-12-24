import 'package:descpy_app/core/application/health_monitor.dart';
import 'package:descpy_app/core/domain/health_report.dart';
import 'package:descpy_app/core/domain/sidecar_exception.dart';
import 'package:descpy_app/core/domain/sidecar_state.dart';
import 'package:descpy_app/core/presentation/bloc/health_bloc.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../../support/fake_app_sidecar.dart';
import '../../../support/fake_sidecar_api.dart';
import '../../../support/reported_errors.dart';

void main() {
  late FakeSidecarApi api;
  late FakeSidecar sidecar;
  late HealthBloc bloc;
  late List<Object> errors;

  setUp(() async {
    errors = reportedErrors();
    api = FakeSidecarApi();
    sidecar = FakeSidecar(const SidecarRunning());
    final monitor = HealthMonitor(api, sidecar);
    addTearDown(monitor.dispose);
    bloc = HealthBloc(monitor)..add(const HealthStarted());
    addTearDown(bloc.close);
    await pumpEventQueue();
  });

  test('follows the monitor', () async {
    expect(bloc.state.isHealthy, isTrue);

    sidecar.become(const SidecarRestarting());
    await pumpEventQueue();

    expect(bloc.state.canMirror, isFalse);
  });

  test('checks again', () async {
    const problem = Unhealthy(reason: 'r', hint: 'h');
    api.health = problem;

    bloc.add(const HealthCheckRequested());
    await pumpEventQueue();

    expect(bloc.state.report, problem);
    expect(sidecar.countStartsAgain(), 0);
  });

  test('starts the sidecar again and checks', () async {
    bloc.add(const HealthServiceRestartRequested());
    await pumpEventQueue();
    expect(sidecar.countStartsAgain(), 1);
    expect(bloc.state.sidecar, isA<SidecarStarting>());

    sidecar.become(const SidecarRunning());
    await pumpEventQueue();
    expect(api.healthCalls, 2);
    expect(bloc.state.isHealthy, isTrue);
  });

  test('reports each unexpected error once, and no expected one', () async {
    api.healthError = const SidecarUnreachableException();
    bloc.add(const HealthCheckRequested());
    await pumpEventQueue();
    expect(errors, isEmpty);

    api.healthError = const FormatException('odd');
    bloc.add(const HealthCheckRequested());
    await pumpEventQueue();
    api.healthError = null;
    bloc.add(const HealthCheckRequested());
    await pumpEventQueue();
    expect(errors, [isA<FormatException>()]);
  });

  test('stops following once closed', () async {
    await bloc.close();
    sidecar.become(const SidecarRestarting());
    await pumpEventQueue();

    expect(bloc.isClosed, isTrue);
    expect(bloc.state.canMirror, isTrue);
  });
}
