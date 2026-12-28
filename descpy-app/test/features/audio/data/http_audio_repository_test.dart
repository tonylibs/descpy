import 'dart:async';
import 'dart:convert';

import 'package:descpy_app/core/data/sidecar_client.dart';
import 'package:descpy_app/core/domain/sidecar_exception.dart';
import 'package:descpy_app/features/audio/data/http_audio_repository.dart';
import 'package:descpy_app/features/audio/domain/sound_status.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

import '../../../support/fake_event_server.dart';

const nowPlayingJson = {
  'track': 'Tone One, The Sines, Basic',
  'app': 'Example Music',
  'is_playing': true,
  'buttons': ['play_pause', 'next'],
};
const soundJson = {
  'state': 'playing',
  'reason': null,
  'window_plays': true,
  'now_playing': nowPlayingJson,
};

void main() {
  group('watchSound', () {
    late FakeEventServer server;
    late http.Client client;

    setUp(() async {
      server = await FakeEventServer.start();
      client = http.Client();
    });

    tearDown(() async {
      client.close();
      await server.close();
    });

    Future<(StreamIterator<SoundStatus>, FakeConnection)> open(
      Object? body, {
      String serial = '1A2B3C4D',
    }) async {
      final api = HttpAudioRepository(
        SidecarClient(baseUrl: server.url, client: client),
      );
      final sounds = StreamIterator(api.watchSound(serial));
      final first = sounds.moveNext();
      final connection = await server.next();
      connection
        ..startEvents()
        ..send('data: ${jsonEncode(body)}\n\n');
      await first;
      return (sounds, connection);
    }

    test('reads every field, and closes the connection', () async {
      final (sounds, connection) = await open(soundJson);
      expect(
        connection.request,
        startsWith('GET /devices/1A2B3C4D/audio/events HTTP/1.1'),
      );
      expect(
        sounds.current,
        const SoundStatus(
          state: SoundState.playing,
          windowPlays: true,
          nowPlaying: NowPlaying(
            track: 'Tone One, The Sines, Basic',
            app: 'Example Music',
            isPlaying: true,
            buttons: {MediaButton.playPause, MediaButton.next},
          ),
        ),
      );
      await sounds.cancel();
      await connection.closed.timeout(const Duration(seconds: 5));
    });

    test('escapes the serial', () async {
      final (sounds, connection) = await open(soundJson, serial: 'a/b?c');
      expect(
        connection.request,
        startsWith('GET /devices/a%2Fb%3Fc/audio/events HTTP/1.1'),
      );
      await sounds.cancel();
    });

    for (final (reason, endReason) in [
      ('could_not_start', SoundEndReason.couldNotStart),
      ('unlock_phone', SoundEndReason.unlockPhone),
      ('disconnected', SoundEndReason.disconnected),
      ('stopped', SoundEndReason.stopped),
    ]) {
      test('reads the reason $reason', () async {
        final (sounds, _) = await open({
          ...soundJson,
          'state': 'ended',
          'reason': reason,
          'now_playing': null,
        });
        expect(sounds.current.state, SoundState.ended);
        expect(sounds.current.endReason, endReason);
        expect(sounds.current.nowPlaying, isNull);
        await sounds.cancel();
      });
    }

    test('reads an app that says nothing about itself', () async {
      final (sounds, _) = await open({
        ...soundJson,
        'now_playing': {
          'track': null,
          'app': null,
          'is_playing': null,
          'buttons': <String>[],
        },
      });
      expect(sounds.current.nowPlaying, const NowPlaying(buttons: {}));
      await sounds.cancel();
    });

    for (final (name, body) in <(String, Object?)>[
      ('no object', ['playing']),
      ('missing fields', {'state': 'playing'}),
      ('unknown state', {...soundJson, 'state': 'paused'}),
      ('unknown reason', {...soundJson, 'reason': 'broken'}),
      (
        'unknown button',
        {
          ...soundJson,
          'now_playing': {
            ...nowPlayingJson,
            'buttons': ['stop'],
          },
        },
      ),
      (
        'number as track',
        {
          ...soundJson,
          'now_playing': {...nowPlayingJson, 'track': 1},
        },
      ),
    ]) {
      test('rejects a malformed event: $name', () {
        expect(
          open(body),
          throwsA(
            isA<SidecarResponseException>().having(
              (error) => error.message,
              'message',
              'unexpected response from sidecar',
            ),
          ),
        );
      });
    }
  });

  group('requests', () {
    for (final (name, call, path, body)
        in <
          (
            String,
            Future<void> Function(HttpAudioRepository),
            String,
            Map<String, String>,
          )
        >[
          ('start', (api) => api.startAudio('1A'), '/audio/start', {}),
          ('stop', (api) => api.stopAudio('1A'), '/audio/stop', {}),
          for (final (button, value) in [
            (MediaButton.previous, 'previous'),
            (MediaButton.playPause, 'play_pause'),
            (MediaButton.next, 'next'),
          ])
            (
              value,
              (api) => api.pressMediaButton('1A', button),
              '/audio/button',
              {'button': value},
            ),
        ]) {
      test(
        '$name sends one request and reports the detail of an error',
        () async {
          final sent = <http.Request>[];
          var status = 204;
          final api = HttpAudioRepository(
            SidecarClient(
              baseUrl: Uri.parse('http://127.0.0.1:8000'),
              client: MockClient((request) async {
                sent.add(request);
                return http.Response(
                  status == 204 ? '' : '{"detail": "Try again."}',
                  status,
                );
              }),
            ),
          );
          await call(api);
          expect(sent.single.method, 'POST');
          expect(sent.single.url.path, path);
          expect(jsonDecode(sent.single.body), {'serial': '1A', ...body});

          status = 502;
          await expectLater(
            call(api),
            throwsA(
              const SidecarResponseException('Try again.', statusCode: 502),
            ),
          );
          expect(sent, hasLength(2), reason: 'a failure is not repeated');
        },
      );
    }
  });

  test('the text of the objects never holds the track', () {
    const nowPlaying = NowPlaying(track: 'Tone One');
    const sound = SoundStatus(nowPlaying: nowPlaying);
    expect('$nowPlaying $sound', isNot(contains('Tone')));
  });
}
