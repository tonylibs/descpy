import 'dart:io';

import 'package:flutter_test/flutter_test.dart';

import 'fake_event_server.dart';

void main() {
  test('ignores writes after the client has left', () async {
    final server = await FakeEventServer.start();
    addTearDown(server.close);
    final client = await Socket.connect(server.url.host, server.url.port);
    client.write('GET / HTTP/1.1\r\n\r\n');
    final connection = await server.next();

    client.destroy();
    await connection.closed;
    // The first write can still succeed; a later one fails.
    for (var i = 0; i < 5; i++) {
      connection.send('too late');
      await Future<void>.delayed(const Duration(milliseconds: 20));
    }
  });
}
