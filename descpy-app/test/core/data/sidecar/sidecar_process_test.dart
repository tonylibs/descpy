import 'dart:async';
import 'dart:io';

import 'package:descpy_app/core/data/app_config.dart';
import 'package:descpy_app/core/data/http_health_repository.dart';
import 'package:descpy_app/core/data/sidecar/sidecar_process.dart';
import 'package:descpy_app/core/data/sidecar_client.dart';
import 'package:descpy_app/core/domain/sidecar_state.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;

import '../../../support/fake_sidecar_exe.dart';

const _patience = Duration(seconds: 15);

// Long enough that only the tests about these limits reach them.
const _limits = SidecarLimits(
  start: Duration(seconds: 15),
  restartDelay: Duration(milliseconds: 50),
  stableAfter: Duration(minutes: 1),
  probeInterval: Duration(milliseconds: 100),
);

/// A [SidecarProcess] with the fake sidecar, and every state it reported.
class _Subject {
  _Subject._(this.folder, this.port, this.client);

  static Future<_Subject> create(
    FakeSidecarExe fake, {
    List<String> options = const [],
    SidecarLimits limits = _limits,
    String? executable,
    String? logFolder,
  }) async {
    final folder = fake.newFolder();
    final client = http.Client();
    final subject = _Subject._(folder, await chooseFreePort(), client);
    final url = Uri.parse('http://127.0.0.1:${subject.port}');
    subject.process = SidecarProcess(
      launch: SidecarLaunch(
        executable: executable ?? fake.path,
        arguments: ['--folder=${folder.path}', ...options],
        logFolder: logFolder ?? subject.logFolder,
      ),
      baseUrl: url,
      health: HttpHealthRepository(SidecarClient(baseUrl: url, client: client)),
      onChange: subject._onChange,
      limits: limits,
    );
    addTearDown(subject._close);
    return subject;
  }

  final Directory folder;
  final int port;
  final http.Client client;
  late final SidecarProcess process;
  final states = <SidecarState>[];
  final _changes = StreamController<SidecarState>.broadcast();

  String get logFolder => '${folder.path}${Platform.pathSeparator}logs';
  String get log => File('$logFolder/sidecar.log').readAsStringSync();
  List<int> get pids => startedPids(folder);

  void _onChange(SidecarState state) {
    states.add(state);
    _changes.add(state);
  }

  /// Waits for the next change, which has to be a [T].
  Future<T> next<T extends SidecarState>() async {
    final state = await _changes.stream.first.timeout(_patience);
    expect(state, isA<T>());
    return state as T;
  }

  Future<void> startAndRun() async {
    process.start();
    await next<SidecarRunning>();
  }

  Future<void> _close() async {
    process.dispose();
    client.close();
    for (final pid in pids) {
      await expectStopped(pid);
    }
  }
}

Future<void> expectStopped(int pid) async {
  final watch = Stopwatch()..start();
  while (isProcessRunning(pid)) {
    if (watch.elapsed > const Duration(seconds: 5)) {
      fail('process $pid is still running');
    }
    await Future<void>.delayed(const Duration(milliseconds: 10));
  }
}

void main() {
  late FakeSidecarExe fake;

  setUpAll(() async => fake = await FakeSidecarExe.compile());
  tearDownAll(() => fake.delete());

  group('start', () {
    test('runs once health answers', () async {
      final subject = await _Subject.create(fake);

      await subject.startAndRun();

      expect(isProcessRunning(subject.pids.single), isTrue);
      expect(subject.states, hasLength(1));
    });

    test('waits for a slow sidecar', () async {
      final subject = await _Subject.create(
        fake,
        options: ['--answer-after=1000'],
      );
      final watch = Stopwatch()..start();

      await subject.startAndRun();

      expect(watch.elapsedMilliseconds, greaterThanOrEqualTo(1000));
      expect(subject.pids, hasLength(1));
    });

    test('counts an unhealthy sidecar as started', () async {
      final subject = await _Subject.create(fake, options: ['--unhealthy']);

      await subject.startAndRun();
    });

    test('fails at once without the executable', () async {
      final subject = await _Subject.create(fake, executable: 'C:/none.exe');

      subject.process.start();

      final failed = await subject.next<SidecarFailed>();
      expect(failed.reason, SidecarFailure.filesMissing);
    });

    test('fails when the executable cannot be started', () async {
      final notAProgram = File('${fake.newFolder().path}/broken.exe')
        ..writeAsStringSync('not a program');
      final subject = await _Subject.create(fake, executable: notAProgram.path);

      subject.process.start();

      final failed = await subject.next<SidecarFailed>();
      expect(failed.reason, SidecarFailure.couldNotStart);
    });

    test('fails without a second try when the sidecar exits early', () async {
      final subject = await _Subject.create(fake, options: ['--good-starts=0']);

      subject.process.start();

      final failed = await subject.next<SidecarFailed>();
      expect(failed.reason, SidecarFailure.couldNotStart);
      await Future<void>.delayed(_limits.restartDelay * 4);
      expect(subject.pids, hasLength(1));
    });

    test('fails and stops the process after the time limit', () async {
      final subject = await _Subject.create(
        fake,
        options: ['--never-answer'],
        limits: const SidecarLimits(start: Duration(seconds: 2)),
      );

      subject.process.start();

      final failed = await subject.next<SidecarFailed>();
      expect(failed.reason, SidecarFailure.couldNotStart);
      expect(isProcessRunning(subject.pids.single), isFalse);
    });
  });

  group('restart', () {
    test('brings a killed sidecar back at the same address', () async {
      final subject = await _Subject.create(fake);
      await subject.startAndRun();

      Process.killPid(subject.pids.single);
      await subject.next<SidecarRestarting>();
      await subject.next<SidecarRunning>();

      expect(subject.pids, hasLength(2));
      final health = Uri.parse('http://127.0.0.1:${subject.port}/health');
      expect((await http.get(health)).statusCode, 200);
    });

    test('gives up after three in a row', () async {
      final subject = await _Subject.create(fake);
      await subject.startAndRun();

      for (var i = 0; i < 3; i++) {
        Process.killPid(subject.pids.last);
        await subject.next<SidecarRestarting>();
        await subject.next<SidecarRunning>();
      }
      Process.killPid(subject.pids.last);
      await subject.next<SidecarRestarting>();

      final failed = await subject.next<SidecarFailed>();
      expect(failed.reason, SidecarFailure.keptStopping);
      expect(subject.pids, hasLength(4));
    });

    test('counts restarts that fail', () async {
      final subject = await _Subject.create(fake, options: ['--good-starts=1']);
      await subject.startAndRun();

      Process.killPid(subject.pids.single);
      await subject.next<SidecarRestarting>();

      final failed = await subject.next<SidecarFailed>();
      expect(failed.reason, SidecarFailure.keptStopping);
      expect(subject.pids, hasLength(4));
    });

    test('says so when the files are gone by then', () async {
      final copy = await File(fake.path)
          .copy('${fake.newFolder().path}/copy.exe');
      final subject = await _Subject.create(fake, executable: copy.path);
      await subject.startAndRun();
      // Windows lets a running program be renamed, but not deleted.
      await copy.rename('${copy.path}.gone');

      Process.killPid(subject.pids.single);
      await subject.next<SidecarRestarting>();

      final failed = await subject.next<SidecarFailed>();
      expect(failed.reason, SidecarFailure.filesMissing);
    });

    test('starts counting again after a stable run', () async {
      final subject = await _Subject.create(
        fake,
        limits: const SidecarLimits(
          restartDelay: Duration(milliseconds: 50),
          stableAfter: Duration.zero,
        ),
      );
      await subject.startAndRun();

      for (var i = 0; i < 5; i++) {
        Process.killPid(subject.pids.last);
        await subject.next<SidecarRestarting>();
        await subject.next<SidecarRunning>();
      }

      expect(subject.pids, hasLength(6));
    });
  });

  group('start again', () {
    test('works after a failure, with a full set of restarts', () async {
      final subject = await _Subject.create(fake, options: ['--good-starts=1']);
      await subject.startAndRun();
      Process.killPid(subject.pids.single);
      await subject.next<SidecarRestarting>();
      await subject.next<SidecarFailed>();

      // Forget the earlier starts, so that the next one works.
      final starts = File('${subject.folder.path}/starts.txt')..deleteSync();
      await subject.startAndRun();
      Process.killPid(startedPids(subject.folder).single);
      await subject.next<SidecarRestarting>();
      await subject.next<SidecarFailed>();

      expect(starts.readAsLinesSync(), hasLength(4));
    });

    test('replaces a process that still runs', () async {
      final subject = await _Subject.create(fake);
      await subject.startAndRun();
      final hanging = subject.pids.single;

      await subject.startAndRun();

      expect(subject.pids, hasLength(2));
      await expectStopped(hanging);
      // The exit of the old process must not look like a crash of the new one.
      await Future<void>.delayed(_limits.restartDelay * 4);
      expect(subject.states, everyElement(isA<SidecarRunning>()));
    });
  });

  group('dispose', () {
    test('stops a running sidecar without restarting it', () async {
      final subject = await _Subject.create(fake);
      await subject.startAndRun();

      subject.process.dispose();

      await expectStopped(subject.pids.single);
      await Future<void>.delayed(_limits.restartDelay * 4);
      expect(subject.pids, hasLength(1));
      expect(subject.states, hasLength(1));
    });

    test('stops a sidecar that is starting', () async {
      final subject = await _Subject.create(fake, options: ['--never-answer']);
      subject.process.start();
      while (subject.pids.isEmpty) {
        await Future<void>.delayed(const Duration(milliseconds: 20));
      }

      subject.process.dispose();

      await expectStopped(subject.pids.single);
      expect(subject.states, isEmpty);
    });

    test('starts nothing when disposed right after start', () async {
      final subject = await _Subject.create(fake);

      subject.process
        ..start()
        ..dispose();

      await Future<void>.delayed(const Duration(milliseconds: 500));
      for (final pid in subject.pids) {
        await expectStopped(pid);
      }
      expect(subject.states, isEmpty);
    });

    test('cancels a planned restart', () async {
      final subject = await _Subject.create(
        fake,
        limits: const SidecarLimits(restartDelay: Duration(milliseconds: 300)),
      );
      await subject.startAndRun();
      Process.killPid(subject.pids.single);
      await subject.next<SidecarRestarting>();

      subject.process.dispose();

      await Future<void>.delayed(const Duration(milliseconds: 800));
      expect(subject.pids, hasLength(1));
    });
  });

  group('log', () {
    test('has the output and the exit code of a failure', () async {
      final subject = await _Subject.create(fake, options: ['--good-starts=0']);

      subject.process.start();
      await subject.next<SidecarFailed>();

      expect(subject.log, contains('fake failure'));
      expect(subject.log, contains('exit code 3'));
      expect(subject.log, contains('port ${subject.port}'));
    });

    test('notes when the sidecar is ready and restarted', () async {
      final subject = await _Subject.create(fake);
      await subject.startAndRun();
      // The smoke test of the release reads these two.
      expect(
        subject.log,
        contains('started as process ${subject.pids.single}\n'),
      );
      expect(subject.log, contains('ready on port ${subject.port}\n'));

      Process.killPid(subject.pids.single);
      await subject.next<SidecarRestarting>();
      await subject.next<SidecarRunning>();

      expect(subject.log, contains('restart 1 of 3'));
    });

    test('does not hold up a sidecar that prints a lot', () async {
      final subject = await _Subject.create(fake, options: ['--print=3000000']);

      await subject.startAndRun();

      expect(subject.log.length, greaterThan(3000000));
    });

    test('is optional', () async {
      final file = File('${fake.newFolder().path}/file')..createSync();
      final subject = await _Subject.create(fake, logFolder: file.path);

      await subject.startAndRun();
    });
  });
}
