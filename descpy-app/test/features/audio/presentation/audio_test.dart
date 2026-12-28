import 'package:descpy_app/app_mode.dart';
import 'package:descpy_app/core/domain/device.dart';
import 'package:descpy_app/core/domain/sidecar_exception.dart';
import 'package:descpy_app/features/audio/domain/sound_status.dart';
import 'package:flutter/semantics.dart';
import 'package:flutter/services.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../../support/fake_sidecar_api.dart';
import '../../../support/pump_app.dart';

const android10 = Device(
  name: 'Moto G',
  serial: '5E6F',
  state: DeviceState.ready,
  androidVersion: '10',
  apiLevel: 29,
);
const tooOld = 'Needs Android 11 or later. This phone has Android 10.';
const hint = 'The phone itself is silent while this plays.';
const windowPlays = 'The sound goes on for the open window of this phone.';
const track = 'Tone One, The Sines, Basic';
const connecting = SoundStatus(state: SoundState.connecting);
const playing = SoundStatus(state: SoundState.playing);

final audioCard = find.byKey(const ValueKey(AppMode.audio));

SoundStatus playingWith(NowPlaying nowPlaying) =>
    SoundStatus(state: SoundState.playing, nowPlaying: nowPlaying);

Finder inAudioCard(String text) =>
    find.descendant(of: audioCard, matching: find.text(text));

Future<void> chooseAudio(WidgetTester tester) =>
    scrollAndTap(tester, inAudioCard('Audio'));

Future<void> push(
  WidgetTester tester,
  FakeSidecarApi api,
  SoundStatus sound, {
  String? serial,
}) async {
  api.pushSound(serial ?? pixel.serial, sound);
  await tester.pumpAndSettle();
}

/// Whether the media button with this name can be pressed.
bool isMediaButtonEnabled(WidgetTester tester, String name) {
  final data = tester
      .getSemantics(
        find.descendant(of: find.byTooltip(name), matching: find.byType(Icon)),
      )
      .getSemanticsData();
  expect(data.tooltip, name);
  expect(data.flagsCollection.isButton, isTrue);
  return data.hasAction(SemanticsAction.tap);
}

void main() {
  testWidgets('starts, shows each state, and stops', (tester) async {
    final api = FakeSidecarApi();
    await pumpApp(tester, api);
    expect(inAudioCard("Play your phone's sound on this PC."), findsOneWidget);
    await chooseAudio(tester);
    expect(find.text('Audio on Pixel 8'), findsOneWidget);
    expect(find.text(hint), findsOneWidget);
    expect(find.byTooltip('Next'), findsNothing);

    await scrollAndTap(tester, find.text('Start'));
    expect(api.audioCalls, ['start ${pixel.serial}']);
    expect(find.text('Connecting…'), findsOneWidget);
    expect(isButtonEnabled(tester, 'Stop'), isTrue);
    await push(tester, api, connecting);
    expect(find.text('Connecting…'), findsOneWidget);
    expect(isButtonEnabled(tester, 'Stop'), isTrue);
    expect(find.text('Sound is on'), findsNothing);
    expect(find.byTooltip('Next'), findsNothing);

    await push(tester, api, playing);
    expect(find.text('Connecting…'), findsNothing);
    expect(find.text('Sound is on'), findsOneWidget);
    final status = tester.getSemantics(find.text('Sound is on'));
    expect(status.getSemanticsData().flagsCollection.isLiveRegion, isTrue);

    await scrollAndTap(tester, find.text('Stop'));
    await push(tester, api, const SoundStatus());
    expect(api.audioCalls.last, 'stop ${pixel.serial}');
    expect(find.text('Sound is on'), findsNothing);
    expect(find.byTooltip('Next'), findsNothing);
    expect(isButtonEnabled(tester, 'Start'), isTrue);
  });

  for (final (reason, text) in [
    (
      SoundEndReason.couldNotStart,
      "The sound couldn't be turned on. Check that the phone is connected, then "
          'try again.',
    ),
    (
      SoundEndReason.unlockPhone,
      "The sound couldn't be turned on. Unlock the phone, then try again.",
    ),
    (
      SoundEndReason.disconnected,
      'The phone was disconnected, so the sound was turned off.',
    ),
    (
      SoundEndReason.stopped,
      'The sound stopped unexpectedly. You can start it again.',
    ),
  ]) {
    testWidgets('says why the sound ended: ${reason.name}', (tester) async {
      final api = FakeSidecarApi();
      await pumpApp(tester, api);
      await chooseAudio(tester);
      await push(tester, api, playing);
      await push(
        tester,
        api,
        SoundStatus(state: SoundState.ended, endReason: reason),
      );
      expect(find.text(text), findsOneWidget);
      expect(find.text('Sound is on'), findsNothing);
      expect(isButtonEnabled(tester, 'Start'), isTrue);
    });
  }

  testWidgets('keeps the reason after the phone is gone', (tester) async {
    final api = FakeSidecarApi()..sounds[pixel.serial] = playing;
    await pumpApp(tester, api);
    await chooseAudio(tester);
    await push(
      tester,
      api,
      const SoundStatus(
        state: SoundState.ended,
        endReason: SoundEndReason.disconnected,
      ),
    );
    api.watch.push(const []);
    await tester.pumpAndSettle();
    expect(find.textContaining('The phone was disconnected'), findsOneWidget);
    expect(find.text('A ready device is needed.'), findsOneWidget);
    expect(isButtonEnabled(tester, 'Start'), isFalse);
  });

  testWidgets('says that an open window keeps the sound', (tester) async {
    final api = FakeSidecarApi()..sounds[pixel.serial] = playing;
    await pumpApp(tester, api);
    await chooseAudio(tester);
    await scrollAndTap(tester, find.text('Stop'));
    await push(tester, api, const SoundStatus(windowPlays: true));
    expect(find.text(windowPlays), findsOneWidget);
    expect(isButtonEnabled(tester, 'Start'), isTrue);
  });

  testWidgets('still shows the sound after another mode or phone', (
    tester,
  ) async {
    final api = FakeSidecarApi(devices: const [pixel, galaxy]);
    api.sounds[pixel.serial] = playing;
    await pumpApp(tester, api);
    await scrollAndTap(tester, find.text(pixel.name));
    await chooseAudio(tester);
    expect(find.text('Sound is on'), findsOneWidget);
    await scrollAndTap(tester, find.text('Mirror'));
    expect(api.openSoundWatches, isEmpty);
    await chooseAudio(tester);
    await pumpRestart(tester);
    expect(find.text('Sound is on'), findsOneWidget);

    await scrollAndTap(tester, find.text(galaxy.name));
    await pumpRestart(tester);
    expect(find.text('Sound is on'), findsNothing);
    expect(isButtonEnabled(tester, 'Start'), isTrue);
    await scrollAndTap(tester, find.text(pixel.name));
    await pumpRestart(tester);
    expect(find.text('Sound is on'), findsOneWidget);
    expect(api.audioCalls, isEmpty);
  });

  group('media controls', () {
    Future<FakeSidecarApi> pumpPlaying(
      WidgetTester tester,
      SoundStatus sound,
    ) async {
      final api = FakeSidecarApi()..sounds[pixel.serial] = sound;
      await pumpApp(tester, api);
      await chooseAudio(tester);
      return api;
    }

    testWidgets('show what plays, and send one press per click', (
      tester,
    ) async {
      final api = await pumpPlaying(
        tester,
        playingWith(
          const NowPlaying(track: track, app: 'Example Music', isPlaying: true),
        ),
      );
      expect(find.text(track), findsOneWidget);
      expect(find.text('Example Music · Playing'), findsOneWidget);
      for (final name in ['Previous', 'Play or pause', 'Next']) {
        await scrollAndTap(tester, find.byTooltip(name));
      }
      expect(api.audioCalls, [
        'previous ${pixel.serial}',
        'playPause ${pixel.serial}',
        'next ${pixel.serial}',
      ]);

      await push(
        tester,
        api,
        playingWith(
          const NowPlaying(
            track: 'Tone Two',
            app: 'Example Music',
            isPlaying: false,
          ),
        ),
      );
      expect(find.text(track), findsNothing);
      expect(find.text('Tone Two'), findsOneWidget);
      expect(find.text('Example Music · Paused'), findsOneWidget);
      expect(find.text('Sound is on'), findsOneWidget);
    });

    testWidgets('disable what the app does not support', (tester) async {
      await pumpPlaying(
        tester,
        playingWith(const NowPlaying(buttons: {MediaButton.playPause})),
      );
      expect(isMediaButtonEnabled(tester, 'Previous'), isFalse);
      expect(isMediaButtonEnabled(tester, 'Play or pause'), isTrue);
      expect(isMediaButtonEnabled(tester, 'Next'), isFalse);
    });

    testWidgets('are all enabled if nothing is known', (tester) async {
      await pumpPlaying(tester, playing);
      expect(find.textContaining('Playing'), findsNothing);
      expect(find.textContaining('Paused'), findsNothing);
      for (final name in ['Previous', 'Play or pause', 'Next']) {
        expect(isMediaButtonEnabled(tester, name), isTrue);
      }
    });

    testWidgets('show a press that failed', (tester) async {
      final api = await pumpPlaying(tester, playing);
      const message = 'The button press may not have reached the phone.';
      api.audioButtonError = const SidecarResponseException(message);
      await scrollAndTap(tester, find.byTooltip('Next'));
      expect(find.text(message), findsOneWidget);
      expect(find.text('Sound is on'), findsOneWidget);
      expect(api.audioCalls, hasLength(1));
    });
  });

  testWidgets('is not offered on a phone that is too old', (tester) async {
    final api = FakeSidecarApi(devices: const [pixel, android10]);
    await pumpApp(tester, api);
    await chooseAudio(tester);
    await scrollAndTap(tester, find.text(android10.name));
    // On the card, and next to the button.
    expect(find.text(tooOld), findsNWidgets(2));
    expect(isButtonEnabled(tester, 'Start'), isFalse);

    await scrollAndTap(tester, find.text('Mirror'));
    await chooseAudio(tester);
    expect(find.text('Start'), findsNothing, reason: 'the card is disabled');
  });

  testWidgets('works with the keyboard, and keeps the focus on the button', (
    tester,
  ) async {
    final api = FakeSidecarApi();
    await pumpApp(tester, api);
    await chooseAudio(tester);
    await tabTo(tester, 'Start');
    await tester.sendKeyEvent(LogicalKeyboardKey.enter);
    await tester.pumpAndSettle();
    await push(tester, api, playing);
    await tester.sendKeyEvent(LogicalKeyboardKey.enter);
    await tester.pumpAndSettle();
    expect(api.audioCalls, ['start ${pixel.serial}', 'stop ${pixel.serial}']);
  });

  testWidgets('stays usable in a narrow window with 2x text', (tester) async {
    useNarrowWindowWithLargeText(tester);
    final api = FakeSidecarApi(devices: const [pixel, android10]);
    await pumpApp(tester, api);
    await scrollAndTap(tester, find.text(pixel.name));
    await chooseAudio(tester);
    await scrollAndTap(tester, find.text('Start'));
    await push(tester, api, connecting);
    await push(
      tester,
      api,
      playingWith(
        NowPlaying(
          track: 'A very long title ' * 16,
          app: 'An app with quite a long name',
          isPlaying: true,
        ),
      ),
    );
    api.audioButtonError = const SidecarResponseException(
      'The button press may not have reached the phone. Check that it is '
      'connected, then try again.',
    );
    for (final name in ['Previous', 'Play or pause', 'Next']) {
      await scrollAndTap(tester, find.byTooltip(name));
    }
    await scrollAndTap(tester, find.text('Stop'));
    expect(api.audioCalls, hasLength(5));
    await push(tester, api, const SoundStatus(windowPlays: true));
    await tester.ensureVisible(find.text(windowPlays));
    await push(
      tester,
      api,
      const SoundStatus(
        state: SoundState.ended,
        endReason: SoundEndReason.couldNotStart,
      ),
    );
    await tester.ensureVisible(find.text(hint));
    await scrollAndTap(tester, find.text(android10.name));
    expect(find.text(tooOld), findsNWidgets(2));
  });
}
