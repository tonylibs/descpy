import 'dart:async';

import 'package:descpy_app/core/domain/device.dart';
import 'package:descpy_app/core/domain/health_report.dart';
import 'package:descpy_app/core/domain/sidecar_exception.dart';
import 'package:descpy_app/features/audio/domain/sound_status.dart';
import 'package:descpy_app/features/audio/presentation/bloc/audio_bloc.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../../../support/fake_sidecar_api.dart';
import '../../../../support/monitors.dart';
import '../../../../support/pump_app.dart';
import '../../../../support/reported_errors.dart';

const off = SoundStatus();
const connecting = SoundStatus(state: SoundState.connecting);
const playing = SoundStatus(state: SoundState.playing);
const disconnected = SoundStatus(
  state: SoundState.ended,
  endReason: SoundEndReason.disconnected,
);
const failure = SidecarResponseException("The phone didn't answer.");
const unreachable = SidecarUnreachableException();

/// Runs [body] with a fake clock, so that nothing really waits.
void testAudio(
  String description,
  FakeSidecarApi Function() createApi,
  Future<void> Function(
    WidgetTester tester,
    FakeSidecarApi api,
    AudioBloc bloc,
    Monitors monitors,
  )
  body,
) => testWidgets(description, (tester) async {
  final api = createApi();
  final monitors = Monitors(api);
  final bloc = AudioBloc(
    repository: api,
    health: monitors.health,
    devices: monitors.devices,
  );
  await pumpRestart(tester);
  bloc.add(const AudioOpened());
  await pumpRestart(tester);
  await body(tester, api, bloc, monitors);
  unawaited(bloc.close());
  unawaited(monitors.close());
  await pumpRestart(tester);
});

void main() {
  final serial = pixel.serial;

  testAudio('follows the target only while open', FakeSidecarApi.new, (
    tester,
    api,
    bloc,
    _,
  ) async {
    expect(bloc.state.device, pixel);
    expect(bloc.state.sound, off);
    api.pushSound(serial, playing);
    await pumpRestart(tester);
    expect(bloc.state.isPlaying, isTrue);

    bloc.add(const AudioClosed());
    await pumpRestart(tester);
    expect(api.openSoundWatches, isEmpty);
    expect(bloc.state.sound, isNull);
    expect(api.audioCalls, isEmpty, reason: 'the sound goes on');

    bloc.add(const AudioOpened());
    await pumpRestart(tester);
    expect(bloc.state.sound, playing);
    expect(api.openSoundWatches, hasLength(1));
  });

  testAudio('starts, and shows what the sidecar reports', FakeSidecarApi.new, (
    tester,
    api,
    bloc,
    _,
  ) async {
    bloc.add(const AudioStartRequested());
    await pumpRestart(tester);
    // Answered, but not reported yet.
    expect(bloc.state.isConnecting, isTrue);
    expect(bloc.state.canStop, isTrue);
    bloc.add(const AudioStartRequested());
    await pumpRestart(tester);
    expect(api.audioCalls, ['start $serial']);

    api.pushSound(serial, connecting);
    await pumpRestart(tester);
    expect(bloc.state.isStarting, isFalse);
    expect(bloc.state.isConnecting, isTrue);
    api.pushSound(serial, playing);
    await pumpRestart(tester);
    expect(bloc.state.isPlaying, isTrue);
    expect(bloc.state.isConnecting, isFalse);
  });

  testAudio('a failed start only adds a message', FakeSidecarApi.new, (
    tester,
    api,
    bloc,
    _,
  ) async {
    api.audioStartError = failure;
    final healthCalls = api.healthCalls;
    bloc.add(const AudioStartRequested());
    await pumpRestart(tester);
    expect(bloc.state.error, failure.message);
    expect(bloc.state.sound, off);
    expect(bloc.state.canStart, isTrue);
    expect(api.healthCalls, healthCalls + 1);

    api.audioStartError = null;
    bloc.add(const AudioStartRequested());
    await pumpRestart(tester);
    expect(bloc.state.error, isNull);
  });

  testAudio(
    'a stop during a start is sent after the start',
    () => FakeSidecarApi()..audioStartGate = Completer(),
    (tester, api, bloc, _) async {
      bloc.add(const AudioStartRequested());
      await pumpRestart(tester);
      bloc.add(const AudioStopRequested());
      await pumpRestart(tester);
      expect(bloc.state.isConnecting, isFalse);
      expect(bloc.state.isStopping, isTrue);
      expect(api.audioCalls, ['start $serial']);

      // Also when that start fails, which nobody has to know any more.
      api.audioStartError = failure;
      api.audioStartGate!.complete();
      await pumpRestart(tester);
      expect(api.audioCalls, ['start $serial', 'stop $serial']);
      expect(bloc.state.isStopping, isFalse);
      expect(bloc.state.error, isNull);
      expect(bloc.state.canStart, isTrue);
    },
  );

  testAudio(
    'a failed stop keeps the sound on',
    () => FakeSidecarApi()
      ..sounds[pixel.serial] = playing
      ..audioStopError = failure,
    (tester, api, bloc, _) async {
      bloc.add(const AudioStopRequested());
      await pumpRestart(tester);
      expect(bloc.state.error, failure.message);
      expect(bloc.state.isPlaying, isTrue);
      expect(bloc.state.canStop, isTrue);
    },
  );

  testAudio(
    'keeps following a phone that is gone, without starting again',
    () => FakeSidecarApi()..sounds[pixel.serial] = playing,
    (tester, api, bloc, _) async {
      api.watch.push(const []);
      api.pushSound(serial, disconnected);
      await pumpRestart(tester);
      expect(bloc.state.target.device, isNull);
      expect(bloc.state.device, pixel);
      expect(bloc.state.sound, disconnected);
      expect(bloc.state.canStart, isFalse);

      api.watch.push(const [pixel]);
      await pumpRestart(tester);
      expect(bloc.state.sound, disconnected);
      expect(bloc.state.canStart, isTrue);
      expect(api.audioCalls, isEmpty);
      expect(api.soundWatches, hasLength(1));
    },
  );

  testAudio(
    'shows the phone that the user chose',
    () =>
        FakeSidecarApi(devices: const [pixel, galaxy])
          ..sounds[pixel.serial] = playing,
    (tester, api, bloc, monitors) async {
      expect(bloc.state.device, isNull);
      expect(api.soundWatches, isEmpty);
      monitors.devices.select(pixel);
      await pumpRestart(tester);
      expect(bloc.state.isPlaying, isTrue);
      monitors.devices.select(galaxy);
      await pumpRestart(tester);
      expect(bloc.state.sound, off);
      expect(api.openSoundWatches.single.serial, galaxy.serial);
      // Of the other phone.
      api.pushSound(serial, disconnected);
      await pumpRestart(tester);
      expect(bloc.state.sound, off);
    },
  );

  testAudio(
    'ignores the failed start of another phone',
    () =>
        FakeSidecarApi(devices: const [pixel, galaxy])
          ..audioStartGate = Completer(),
    (tester, api, bloc, monitors) async {
      monitors.devices.select(pixel);
      await pumpRestart(tester);
      bloc.add(const AudioStartRequested());
      await pumpRestart(tester);
      monitors.devices.select(galaxy);
      await pumpRestart(tester);
      expect(bloc.state.isStarting, isFalse);
      final healthCalls = api.healthCalls;
      api.audioStartError = failure;
      api.audioStartGate!.complete();
      await pumpRestart(tester);
      expect(bloc.state.error, isNull);
      expect(api.healthCalls, healthCalls);
    },
  );

  testAudio(
    'reconnects and keeps what it knew',
    () => FakeSidecarApi()..sounds[pixel.serial] = playing,
    (tester, api, bloc, _) async {
      final healthCalls = api.healthCalls;
      api.soundError = unreachable;
      api.soundWatches.single.fail(unreachable);
      await pumpRestart(tester);
      for (var i = 0; i < 3; i++) {
        await tester.pump(soundReconnectDelay);
        await pumpRestart(tester);
      }
      expect(api.soundWatches, hasLength(4));
      expect(bloc.state.sound, playing);
      expect(bloc.state.error, isNull);
      expect(api.healthCalls, healthCalls + 1, reason: 'one per interruption');

      api
        ..soundError = null
        ..sounds[serial] = off;
      await tester.pump(soundReconnectDelay);
      await pumpRestart(tester);
      expect(bloc.state.sound, off);

      // Without an error, as the sidecar does when it stops.
      api.openSoundWatches.single.end();
      await tester.pump(soundReconnectDelay);
      await pumpRestart(tester);
      expect(api.openSoundWatches, hasLength(1));
      expect(api.healthCalls, healthCalls + 2);
    },
  );

  testAudio(
    'says why the sound of a phone is unknown, until it is known',
    () => FakeSidecarApi()..soundError = failure,
    (tester, api, bloc, _) async {
      expect(bloc.state.sound, isNull);
      expect(bloc.state.canStart, isFalse);
      expect(bloc.state.error, failure.message);
      api.soundError = null;
      await tester.pump(soundReconnectDelay);
      await pumpRestart(tester);
      expect(bloc.state.sound, off);
      expect(bloc.state.error, isNull);
    },
  );

  testAudio(
    'follows nothing while descpy is not healthy',
    () => FakeSidecarApi(
      health: const Unhealthy(reason: 'A component is missing.', hint: ''),
    ),
    (tester, api, bloc, _) async {
      expect(api.soundWatches, isEmpty);
      bloc.add(const AudioStartRequested());
      await pumpRestart(tester);
      expect(api.audioCalls, isEmpty);
    },
  );

  group('media buttons', () {
    FakeSidecarApi playingApi() =>
        FakeSidecarApi(devices: const [pixel, galaxy])
          ..sounds[pixel.serial] = playing;

    testAudio('are sent once each, in the order of the clicks', playingApi, (
      tester,
      api,
      bloc,
      monitors,
    ) async {
      monitors.devices.select(pixel);
      await pumpRestart(tester);
      api.audioButtonGate = Completer();
      bloc
        ..add(AudioButtonPressed(serial, MediaButton.next))
        ..add(AudioButtonPressed(serial, MediaButton.next))
        ..add(AudioButtonPressed(serial, MediaButton.previous));
      await pumpRestart(tester);
      expect(api.audioCalls, ['next $serial']);
      // The rest still goes to the phone that the user saw.
      monitors.devices.select(galaxy);
      await pumpRestart(tester);
      api.audioButtonGate!.complete();
      await pumpRestart(tester);
      expect(api.audioCalls, [
        'next $serial',
        'next $serial',
        'previous $serial',
      ]);
    });

    testAudio('show a failure and are not sent again', playingApi, (
      tester,
      api,
      bloc,
      monitors,
    ) async {
      monitors.devices.select(pixel);
      await pumpRestart(tester);
      api.audioButtonError = failure;
      bloc.add(AudioButtonPressed(serial, MediaButton.playPause));
      await pumpRestart(tester);
      await tester.pump(const Duration(seconds: 5));
      expect(api.audioCalls, ['playPause $serial']);
      expect(bloc.state.error, failure.message);
      expect(bloc.state.isPlaying, isTrue);

      api.audioButtonError = null;
      bloc.add(AudioButtonPressed(serial, MediaButton.playPause));
      await pumpRestart(tester);
      expect(bloc.state.error, isNull);
    });
  });

  testWidgets('reports errors that nobody expected', (tester) async {
    final errors = reportedErrors();
    final api = FakeSidecarApi()..audioStartError = const FormatException('x');
    final monitors = Monitors(api);
    final bloc = AudioBloc(
      repository: api,
      health: monitors.health,
      devices: monitors.devices,
    );
    await pumpRestart(tester);
    bloc.add(const AudioOpened());
    await pumpRestart(tester);
    bloc.add(const AudioStartRequested());
    await pumpRestart(tester);
    expect(errors, [isA<FormatException>()]);
    expect(bloc.state.error, startsWith('unexpected error'));
    unawaited(bloc.close());
    unawaited(monitors.close());
    await pumpRestart(tester);
  });

  test('the text of the state never holds the track', () {
    const state = AudioState(
      device: Device(name: 'Pixel', serial: '1A', state: DeviceState.ready),
      sound: SoundStatus(nowPlaying: NowPlaying(track: 'Tone One')),
    );
    expect('$state', isNot(contains('Tone')));
  });
}
