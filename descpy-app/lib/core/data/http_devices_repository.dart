import 'dart:async';
import 'dart:convert';

import 'package:descpy_app/core/data/sidecar_client.dart';
import 'package:descpy_app/core/domain/device.dart';
import 'package:descpy_app/core/domain/devices_repository.dart';
import 'package:descpy_app/core/domain/sidecar_exception.dart';
import 'package:http/http.dart' as http;

class HttpDevicesRepository implements DevicesRepository {
  const HttpDevicesRepository(
    this._client, {
    this.silenceLimit = _defaultSilenceLimit,
  });

  // Three times the sidecar's 15-second keepalive.
  static const _defaultSilenceLimit = Duration(seconds: 45);

  final SidecarClient _client;

  /// How long a device stream may stay silent before it counts as broken.
  final Duration silenceLimit;

  @override
  Stream<List<Device>> watchDevices() =>
      _DeviceStream(_client, silenceLimit).stream;
}

List<Device> _parseDevices(Object? body) {
  final devices = switch (body) {
    {'devices': final List<Object?> items} => [
      for (final item in items) _parseDevice(item),
    ],
    _ => throw const FormatException('invalid devices'),
  };
  // Rows are keyed by serial, so a repeated one can't be shown.
  final serials = {for (final device in devices) device.serial};
  if (serials.length != devices.length) {
    throw const FormatException('duplicate serial');
  }
  return devices;
}

Device _parseDevice(Object? item) {
  if (item is! Map<String, Object?>) {
    throw const FormatException('invalid device');
  }
  // Null when missing too, because a map pattern can't have optional keys.
  final version = (item['android_version'], item['api_level']);
  if ((item, version) case (
    {
      'name': final String name,
      'serial': final String serial,
      'state': final String stateName,
    },
    (final String? androidVersion, final int? apiLevel),
  )) {
    final state = DeviceState.values.asNameMap()[stateName];
    if (state != null) {
      return Device(
        name: name,
        serial: serial,
        state: state,
        androidVersion: androidVersion,
        apiLevel: apiLevel,
      );
    }
  }
  throw const FormatException('invalid device');
}

/// One `GET /devices/events` connection, read as server-sent events.
///
/// Only `data:` lines and the blank lines that end events matter; comments and
/// other fields only show that the connection is alive.
class _DeviceStream {
  _DeviceStream(this._client, this._silenceLimit) {
    _controller = StreamController(onListen: _open, onCancel: _close);
  }

  final SidecarClient _client;
  final Duration _silenceLimit;
  late final StreamController<List<Device>> _controller;
  final _abort = Completer<void>();
  StreamSubscription<String>? _lines;
  Timer? _silence;
  final _data = <String>[];

  Stream<List<Device>> get stream => _controller.stream;

  Future<void> _open() async {
    final request = http.AbortableRequest(
      'GET',
      _client.url(const ['devices', 'events']),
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
      _controller.add(_parseDevices(jsonDecode(text)));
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
