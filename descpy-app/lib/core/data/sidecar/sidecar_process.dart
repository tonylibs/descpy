import 'dart:async';
import 'dart:io';

import 'package:descpy_app/core/data/app_config.dart';
import 'package:descpy_app/core/data/sidecar/sidecar_log.dart';
import 'package:descpy_app/core/domain/health_repository.dart';
import 'package:descpy_app/core/domain/sidecar_exception.dart';
import 'package:descpy_app/core/domain/sidecar_state.dart';
import 'package:flutter/foundation.dart';

/// How patient the app is with its sidecar.
@immutable
class SidecarLimits {
  const SidecarLimits({
    this.start = const Duration(seconds: 30),
    this.restarts = 3,
    this.restartDelay = const Duration(seconds: 1),
    this.stableAfter = const Duration(minutes: 1),
    this.probeInterval = const Duration(milliseconds: 250),
  });

  /// How long a start may take. Antivirus software can slow down the first one.
  final Duration start;

  /// How often to restart in a row before giving up.
  final int restarts;

  final Duration restartDelay;

  /// After running this long, the restarts are counted from zero again.
  final Duration stableAfter;

  /// How long to wait for a connection, and between two tries, during a start.
  final Duration probeInterval;
}

/// Starts the app's own sidecar, watches it and starts it again when it stops.
///
/// It stops the sidecar when disposed. When the whole app ends, Windows does
/// that instead, together with everything the sidecar started (ADR-0012).
class SidecarProcess {
  SidecarProcess({
    required this.launch,
    required this.baseUrl,
    required this.health,
    required this.onChange,
    this.limits = const SidecarLimits(),
  }) : _log = SidecarLog.open(launch.logFolder);

  final SidecarLaunch launch;
  final Uri baseUrl;
  final HealthRepository health;

  /// Gets every new state, except for the start that [start] was called for.
  final void Function(SidecarState state) onChange;
  final SidecarLimits limits;
  final SidecarLog _log;

  Process? _process;

  /// Changes with every [start], so that older work notices that it is outdated.
  Object? _session;

  /// Starts the sidecar with a full set of restarts, in place of a running one.
  void start() {
    final previous = _process;
    final session = _session = Object();
    _kill();
    unawaited(_supervise(session, previous));
  }

  void dispose() {
    _session = null;
    _kill();
    _log.close();
  }

  void _kill() {
    _process?.kill();
    _process = null;
  }

  bool _isCurrent(Object session) => identical(session, _session);

  void _report(Object session, SidecarState state) {
    if (_isCurrent(session)) onChange(state);
  }

  Future<void> _supervise(Object session, Process? previous) async {
    // The old process has to give the port back first.
    await previous?.exitCode;
    if (!_isCurrent(session)) return;

    var failure = await _launch(session);
    var restarts = 0;
    while (failure == null && _isCurrent(session)) {
      _report(session, const SidecarRunning());
      final uptime = Stopwatch()..start();
      await _process?.exitCode;
      if (!_isCurrent(session)) return;
      if (uptime.elapsed >= limits.stableAfter) restarts = 0;

      _report(session, const SidecarRestarting());
      (failure, restarts) = await _restart(session, restarts);
    }
    if (failure != null) _report(session, SidecarFailed(failure));
  }

  /// Tries until the sidecar runs or no restarts are left. Returns why it doesn't
  /// run, if so, and the number of restarts in a row.
  Future<(SidecarFailure?, int)> _restart(Object session, int restarts) async {
    var count = restarts;
    var failure = SidecarFailure.keptStopping;
    while (count < limits.restarts) {
      count++;
      await Future<void>.delayed(limits.restartDelay);
      if (!_isCurrent(session)) return (null, count);
      _log.note('restart $count of ${limits.restarts}');
      switch (await _launch(session)) {
        case null:
          return (null, count);
        case SidecarFailure.filesMissing:
          failure = SidecarFailure.filesMissing;
        case _:
          failure = SidecarFailure.keptStopping;
      }
    }
    _log.note('gave up restarting');
    return (failure, count);
  }

  /// Starts the process once and waits until it answers. Returns null if it does,
  /// or if [session] is outdated.
  Future<SidecarFailure?> _launch(Object session) async {
    _log.note('starting on port ${baseUrl.port}');
    if (!File(launch.executable).existsSync()) {
      _log.note('not found: ${launch.executable}');
      return SidecarFailure.filesMissing;
    }
    final Process process;
    try {
      process = await Process.start(launch.executable, [
        ...launch.arguments,
        '--host',
        baseUrl.host,
        '--port',
        '${baseUrl.port}',
      ]);
    } on ProcessException catch (error) {
      _log.note('could not be started: ${error.message}');
      return SidecarFailure.couldNotStart;
    }
    if (!_isCurrent(session)) {
      process.kill();
      return null;
    }
    _process = process;
    _log.note('started as process ${process.pid}');
    _follow(process);

    if (await _answersInTime(process)) {
      _log.note('ready on port ${baseUrl.port}');
      return null;
    }
    // Already gone, unless the time was up.
    process.kill();
    await process.exitCode;
    return _isCurrent(session) ? SidecarFailure.couldNotStart : null;
  }

  /// Logs the output and the end of [process].
  void _follow(Process process) {
    // Must be read even without a log: a full pipe would block the sidecar.
    process.stdout.listen(_log.add);
    process.stderr.listen(_log.add);
    unawaited(
      process.exitCode.then(
        (code) => _log.note('stopped with exit code $code'),
      ),
    );
  }

  /// Whether [process] answers before it exits and before the time is up.
  Future<bool> _answersInTime(Process process) async {
    final result = Completer<bool>();
    void finish(bool value) {
      if (!result.isCompleted) result.complete(value);
    }

    final timer = Timer(limits.start, () {
      _log.note('did not answer within ${limits.start.inSeconds} seconds');
      finish(false);
    });
    unawaited(process.exitCode.then((_) => finish(false)));
    unawaited(() async {
      while (!result.isCompleted) {
        if (await _answers()) return finish(true);
        await Future<void>.delayed(limits.probeInterval);
      }
    }());
    final isReady = await result.future;
    timer.cancel();
    return isReady;
  }

  /// Any answer counts. Whether descpy is healthy is up to `HealthMonitor`.
  Future<bool> _answers() async {
    if (!await _isListening()) return false;
    try {
      await health.fetchHealth();
      return true;
    } on SidecarUnreachableException {
      return false;
    } on SidecarException {
      return true;
    }
  }

  /// Spares the health request two seconds: that is how long Windows takes to
  /// report that nothing listens on a local port.
  Future<bool> _isListening() async {
    try {
      final socket = await Socket.connect(
        baseUrl.host,
        baseUrl.port,
        timeout: limits.probeInterval,
      );
      socket.destroy();
      return true;
    } on SocketException {
      return false;
    }
  }
}
