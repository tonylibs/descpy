import 'dart:async';
import 'dart:convert';

import 'package:descpy_app/core/data/http_devices_repository.dart';
import 'package:descpy_app/core/data/sidecar_client.dart';
import 'package:descpy_app/core/domain/device.dart';
import 'package:descpy_app/core/domain/sidecar_exception.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;

import '../../support/fake_event_server.dart';

const pixel = '{"name":"Pixel 8","serial":"1A","state":"ready"}';
const waitLimit = Duration(seconds: 5);

String event(String devices) => 'data: {"devices":[$devices]}\n\n';

/// Collects what a device stream delivers.
class Watch {
  Watch(Stream<List<Device>> stream) {
    _subscription = stream.listen(
      _lists.add,
      onError: (Object error) => _errors.add(error),
      onDone: () => _done.complete(),
    );
  }

  late final StreamSubscription<List<Device>> _subscription;
  final _lists = StreamController<List<Device>>();
  final _errors = StreamController<Object>();
  final _done = Completer<void>();
  late final _nextList = StreamIterator(_lists.stream);
  late final _nextError = StreamIterator(_errors.stream);

  Future<List<Device>> next() async {
    expect(await _nextList.moveNext().timeout(waitLimit), isTrue);
    return _nextList.current;
  }

  Future<Object> error() async {
    expect(await _nextError.moveNext().timeout(waitLimit), isTrue);
    return _nextError.current;
  }

  Future<void> get done => _done.future.timeout(waitLimit);

  bool get isDone => _done.isCompleted;

  Future<void> cancel() => _subscription.cancel();
}

void main() {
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

  HttpDevicesRepository api({Duration? timeout, Duration? silenceLimit}) =>
      HttpDevicesRepository(
        SidecarClient(
          baseUrl: server.url,
          client: client,
          timeout: timeout ?? const Duration(seconds: 2),
        ),
        silenceLimit: silenceLimit ?? const Duration(seconds: 5),
      );

  Future<(Watch, FakeConnection)> open({
    Duration? timeout,
    Duration? silenceLimit,
  }) async {
    final watch = Watch(
      api(timeout: timeout, silenceLimit: silenceLimit).watchDevices(),
    );
    return (watch, await server.next());
  }

  test('asks GET /devices/events for an event stream', () async {
    final (watch, connection) = await open();

    expect(connection.request, startsWith('GET /devices/events HTTP/1.1'));
    expect(
      connection.request.toLowerCase(),
      contains('accept: text/event-stream'),
    );
    await watch.cancel();
  });

  test('delivers each event as a device list', () async {
    final (watch, connection) = await open();
    connection
      ..startEvents()
      ..send(event(''))
      ..send(
        event('$pixel,{"name":"2B","serial":"2B","state":"unauthorized"}'),
      );

    expect(await watch.next(), isEmpty);
    expect((await watch.next()).map((d) => (d.name, d.serial, d.state)), [
      ('Pixel 8', '1A', DeviceState.ready),
      ('2B', '2B', DeviceState.unauthorized),
    ]);
    await watch.cancel();
  });

  for (final (fields, version, level) in [
    (',"android_version":"11","api_level":30', '11', 30),
    (',"android_version":null,"api_level":null', null, null),
    ('', null, null),
  ]) {
    test('reads the Android version from "$fields"', () async {
      final (watch, connection) = await open();
      connection
        ..startEvents()
        ..send(event(pixel.replaceFirst('}', '$fields}')));
      final device = (await watch.next()).single;
      expect(device.androidVersion, version);
      expect(device.apiLevel, level);
      await watch.cancel();
    });
  }

  test('reads events split across chunks and \\r\\n line ends', () async {
    final (watch, connection) = await open();
    final text = event(pixel).replaceAll('\n', '\r\n');
    connection.startEvents();
    for (final char in text.split('')) {
      connection.send(char);
    }

    expect((await watch.next()).single.serial, '1A');
    await watch.cancel();
  });

  test('reads a UTF-8 name split inside a character', () async {
    final (watch, connection) = await open();
    final bytes = utf8.encode(
      event('{"name":"Điện thoại","serial":"1A","state":"ready"}'),
    );
    final split = utf8.encode('data: {"devices":[{"name":"Đ').length - 1;
    connection
      ..startEvents()
      ..sendBytes(bytes.sublist(0, split))
      ..sendBytes(bytes.sublist(split));

    expect((await watch.next()).single.name, 'Điện thoại');
    await watch.cancel();
  });

  test('ignores comments and other fields', () async {
    final (watch, connection) = await open();
    connection
      ..startEvents()
      ..send(': ping\n\n')
      ..send('event: devices\nid: 7\nretry: 100\n')
      ..send(event(pixel));

    expect((await watch.next()).single.serial, '1A');
    await watch.cancel();
  });

  test('joins an event split over several data lines', () async {
    final (watch, connection) = await open();
    connection
      ..startEvents()
      ..send('data: {"devices":\ndata:[$pixel]}\n\n');

    expect((await watch.next()).single.serial, '1A');
    await watch.cancel();
  });

  for (final data in [
    'not json',
    '[]',
    '{"devices":null}',
    '{"devices":[$pixel,$pixel]}',
    '{}',
    '{"devices":["1A"]}',
    '{"devices":[{"serial":"1A","state":"ready"}]}',
    '{"devices":[{"name":"Pixel 8","state":"ready"}]}',
    '{"devices":[{"name":"Pixel 8","serial":"1A"}]}',
    '{"devices":[{"name":"x","serial":"y","state":"flying"}]}',
    '{"devices":[{"name":1,"serial":"y","state":"ready"}]}',
    '{"devices":[{"name":"x","serial":"y","state":"ready","android_version":11}]}',
    '{"devices":[{"name":"x","serial":"y","state":"ready","api_level":"30"}]}',
  ]) {
    test('ends with an error on an unexpected event: $data', () async {
      final (watch, connection) = await open();
      connection
        ..startEvents()
        ..send('data: $data\n\n');

      expect(
        await watch.error(),
        isA<SidecarResponseException>().having(
          (e) => e.message,
          'message',
          'unexpected response from sidecar',
        ),
      );
      await watch.done;
      await connection.closed.timeout(waitLimit);
    });
  }

  test('reports the detail of an error response', () async {
    final (watch, connection) = await open();
    connection.respond(503, '{"detail":"adb unavailable: not found"}');

    expect(
      await watch.error(),
      isA<SidecarResponseException>().having(
        (e) => e.message,
        'message',
        'adb unavailable: not found',
      ),
    );
    await watch.done;
  });

  test('reports the status of an error response without detail', () async {
    final (watch, connection) = await open();
    connection.respond(502, 'oops');

    expect(
      await watch.error(),
      isA<SidecarResponseException>().having(
        (e) => e.message,
        'message',
        'sidecar returned HTTP 502',
      ),
    );
    await watch.done;
  });

  test('reports a refused connection as unreachable', () async {
    final url = server.url;
    await server.close();
    final watch = Watch(
      HttpDevicesRepository(SidecarClient(baseUrl: url, client: client))
          .watchDevices(),
    );

    expect(await watch.error(), isA<SidecarUnreachableException>());
    await watch.done;
    server = await FakeEventServer.start();
  });

  test('reports a broken connection as unreachable', () async {
    final (watch, connection) = await open();
    connection
      ..startEvents()
      ..send(event(pixel));
    await watch.next();
    connection.breakOff();

    expect(await watch.error(), isA<SidecarUnreachableException>());
    await watch.done;
  });

  test('reports missing headers as unreachable', () async {
    final (watch, connection) = await open(
      timeout: const Duration(milliseconds: 200),
    );

    expect(await watch.error(), isA<SidecarUnreachableException>());
    await watch.done;
    await connection.closed.timeout(waitLimit);
  });

  test('reports silence as unreachable, but not a slow stream', () async {
    final (watch, connection) = await open(
      silenceLimit: const Duration(milliseconds: 400),
    );
    connection.startEvents();
    for (var i = 0; i < 4; i++) {
      await Future<void>.delayed(const Duration(milliseconds: 200));
      connection.send(': ping\n\n');
    }
    expect(watch.isDone, isFalse);

    expect(await watch.error(), isA<SidecarUnreachableException>());
    await watch.done;
    await connection.closed.timeout(waitLimit);
  });

  test('ends when the sidecar ends the stream', () async {
    final (watch, connection) = await open();
    connection
      ..startEvents()
      ..send(event(pixel));
    await watch.next();
    await connection.end();

    await watch.done;
  });

  test('cancelling before the headers closes the connection', () async {
    final (watch, connection) = await open();

    await watch.cancel();

    await connection.closed.timeout(waitLimit);
  });

  test('cancelling during the stream closes the connection', () async {
    final (watch, connection) = await open();
    connection
      ..startEvents()
      ..send(event(pixel));
    await watch.next();

    await watch.cancel();

    await connection.closed.timeout(waitLimit);
  });
}
