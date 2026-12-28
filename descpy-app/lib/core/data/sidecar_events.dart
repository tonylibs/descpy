import 'dart:async';
import 'dart:convert';

import 'package:descpy_app/core/data/sidecar_client.dart';
import 'package:descpy_app/core/domain/sidecar_exception.dart';
import 'package:http/http.dart' as http;

/// Three times the sidecar's 15-second keepalive.
const defaultSilenceLimit = Duration(seconds: 45);

/// Follows an endpoint that sends server-sent events, each parsed by [parse].
///
/// The connection opens when the stream is listened to and closes when that ends.
/// Every failure becomes a [SidecarException], after which the stream ends. It
/// counts as broken once it was silent for [silenceLimit].
Stream<T> watchSidecarEvents<T>(
  SidecarClient client,
  List<String> path, {
  required T Function(Object? body) parse,
  Duration silenceLimit = defaultSilenceLimit,
}) => _SidecarEvents(client, path, parse, silenceLimit).stream;

/// One connection to an event stream.
///
/// Only `data:` lines and the blank lines that end events matter; comments and
/// other fields only show that the connection is alive.
class _SidecarEvents<T> {
  _SidecarEvents(this._client, this._path, this._parse, this._silenceLimit) {
    _controller = StreamController(onListen: _open, onCancel: _close);
  }

  final SidecarClient _client;
  final List<String> _path;
  final T Function(Object? body) _parse;
  final Duration _silenceLimit;
  late final StreamController<T> _controller;
  final _abort = Completer<void>();
  StreamSubscription<String>? _lines;
  Timer? _silence;
  final _data = <String>[];

  Stream<T> get stream => _controller.stream;

  Future<void> _open() async {
    final request = http.AbortableRequest(
      'GET',
      _client.url(_path),
      abortTrigger: _abort.future,
    )..headers['accept'] = 'text/event-stream';
    final http.StreamedResponse response;
    try {
      response = await _client.client.send(request).timeout(_client.timeout);
      // A timeout, a refused or broken connection, or any other I/O failure.
    } on Exception {
      return _fail(const SidecarUnreachableException());
    }
    // Cancelled or failed meanwhile: the abort trigger ends the response.
    if (_abort.isCompleted) return;
    if (!SidecarClient.isSuccess(response.statusCode)) {
      return _failWith(response);
    }
    _resetSilence();
    _lines = response.stream
        .map((chunk) {
          _resetSilence();
          return chunk;
        })
        .transform(utf8.decoder)
        .transform(const LineSplitter())
        .listen(
          _onLine,
          onError: (Object error) => _fail(switch (error) {
            FormatException() => SidecarClient.unexpectedResponse,
            _ => const SidecarUnreachableException(),
          }),
          onDone: _end,
        );
  }

  Future<void> _failWith(http.StreamedResponse streamed) async {
    try {
      final response = await http.Response.fromStream(streamed)
          .timeout(_client.timeout);
      _fail(_client.errorOf(response));
    } on Exception {
      _fail(const SidecarUnreachableException());
    }
  }

  void _onLine(String line) {
    if (line.isEmpty) return _dispatch();
    if (line.startsWith('data:')) {
      final value = line.substring(5);
      _data.add(value.startsWith(' ') ? value.substring(1) : value);
    }
  }

  void _dispatch() {
    if (_data.isEmpty) return;
    final text = _data.join('\n');
    _data.clear();
    try {
      _controller.add(_parse(jsonDecode(text)));
    } on FormatException {
      _fail(SidecarClient.unexpectedResponse);
    }
  }

  void _resetSilence() {
    _silence?.cancel();
    _silence = Timer(
      _silenceLimit,
      () => _fail(const SidecarUnreachableException()),
    );
  }

  void _fail(SidecarException error) {
    if (_controller.isClosed) return;
    _controller.addError(error);
    _end();
  }

  void _end() {
    if (_controller.isClosed) return;
    unawaited(_close());
    unawaited(_controller.close());
  }

  Future<void> _close() async {
    _silence?.cancel();
    if (!_abort.isCompleted) _abort.complete();
    await _lines?.cancel();
  }
}
