import 'dart:async';
import 'dart:convert';
import 'dart:io';

/// A local HTTP server on a raw socket, so that tests control every byte and see
/// when the client closes its connection.
///
/// It listens on `::1`, because [FakeConnection.closed] must be reliable. On a
/// Windows PC with AdGuard and NordVPN, up to 1 in 100 closes between two sockets
/// on 127.0.0.1 never reached the other side, in Python as well as in Dart.
class FakeEventServer {
  FakeEventServer._(this._server) {
    _server.listen((socket) => _connections.add(FakeConnection._(socket)));
  }

  static Future<FakeEventServer> start() async => FakeEventServer._(
    await ServerSocket.bind(InternetAddress.loopbackIPv6, 0),
  );

  final ServerSocket _server;
  final _connections = StreamController<FakeConnection>();
  late final _queue = StreamIterator(_connections.stream);

  Uri get url => Uri.parse('http://[::1]:${_server.port}');

  /// The next connection a client opens, once its request has arrived.
  Future<FakeConnection> next() async {
    if (!await _queue.moveNext()) throw StateError('server closed');
    final connection = _queue.current;
    await connection.requestReceived;
    return connection;
  }

  Future<void> close() async {
    await _server.close();
    // Not awaited: the queue doesn't read the end of a paused stream.
    unawaited(_connections.close());
  }
}

class FakeConnection {
  FakeConnection._(this._socket) {
    _socket.listen(
      (bytes) {
        _request.addAll(bytes);
        if (!_requestReceived.isCompleted &&
            ascii.decode(_request, allowInvalid: true).contains('\r\n\r\n')) {
          _requestReceived.complete();
        }
      },
      onDone: _markClosed,
      onError: (Object _) => _markClosed(),
    );
    // A write fails when the client has left, which is how many tests end.
    unawaited(_socket.done.then((_) {}, onError: (Object _) => _markClosed()));
  }

  final Socket _socket;
  final _request = <int>[];
  final _requestReceived = Completer<void>();
  final _closed = Completer<void>();

  Future<void> get requestReceived => _requestReceived.future;

  /// Completes when the client has closed the connection.
  Future<void> get closed => _closed.future;

  bool get isClosed => _closed.isCompleted;

  /// The request line and headers, as sent.
  String get request => ascii.decode(_request, allowInvalid: true);

  void _markClosed() {
    if (!_closed.isCompleted) _closed.complete();
  }

  /// Starts an event stream; send its body with [send] and [sendBytes].
  void startEvents({int status = 200}) {
    _socket.write(
      'HTTP/1.1 $status OK\r\n'
      'content-type: text/event-stream\r\n'
      'transfer-encoding: chunked\r\n\r\n',
    );
  }

  /// Answers with a complete JSON body.
  void respond(int status, String body) {
    final bytes = utf8.encode(body);
    _socket
      ..write(
        'HTTP/1.1 $status Error\r\n'
        'content-type: application/json\r\n'
        'content-length: ${bytes.length}\r\n'
        'connection: close\r\n\r\n',
      )
      ..add(bytes);
  }

  void send(String text) => sendBytes(utf8.encode(text));

  /// Sends one chunk of the body.
  void sendBytes(List<int> bytes) {
    _socket
      ..write('${bytes.length.toRadixString(16)}\r\n')
      ..add(bytes)
      ..write('\r\n');
  }

  /// Ends the body as the sidecar does when it ends a stream.
  Future<void> end() async {
    _socket.write('0\r\n\r\n');
    await _socket.flush();
  }

  /// Drops the connection in the middle of the body.
  void breakOff() => _socket.destroy();
}
