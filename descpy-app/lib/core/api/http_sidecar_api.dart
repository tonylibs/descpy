import 'dart:async';
import 'dart:convert';
import 'dart:typed_data';

import 'package:descpy_app/core/api/sidecar_api.dart';
import 'package:descpy_app/core/domain/device.dart';
import 'package:descpy_app/core/domain/health_report.dart';
import 'package:descpy_app/core/domain/sidecar_exception.dart';
import 'package:descpy_app/features/apps/domain/device_app.dart';
import 'package:descpy_app/features/camera/domain/camera_settings.dart';
import 'package:descpy_app/features/dex/domain/dex_settings.dart';
import 'package:descpy_app/features/mirror/domain/device_display.dart';
import 'package:descpy_app/features/mirror/domain/mirror_settings.dart';
import 'package:http/http.dart' as http;

class HttpSidecarApi implements SidecarApi {
  HttpSidecarApi({
    required this.baseUrl,
    required this.client,
    this.timeout = _defaultTimeout,
    this.silenceLimit = _defaultSilenceLimit,
  });

  // Longer than the sidecar's own limits: five seconds for the health check, seven
  // for listing devices with their names, and eight for listing a device's screens.
  static const _defaultTimeout = Duration(seconds: 10);

  // The sidecar gives a device 30 seconds to list its apps. Opening an app may list
  // them first.
  static const _appsTimeout = Duration(seconds: 35);

  // The sidecar watches the camera for 10 seconds, after up to two for asking the
  // phone for its Android version, and nine for the last start of scrcpy there.
  static const _cameraTimeout = Duration(seconds: 30);

  // Three times the sidecar's 15-second keepalive.
  static const _defaultSilenceLimit = Duration(seconds: 45);

  static const _unexpectedResponse = SidecarResponseException(
    'unexpected response from sidecar',
  );

  final Uri baseUrl;
  final http.Client client;
  final Duration timeout;

  /// How long a device stream may stay silent before it counts as broken.
  final Duration silenceLimit;

  @override
  Future<HealthReport> fetchHealth() async {
    final response = await _send(client.get(baseUrl.resolve('/health')));
    return switch (_decodeObject(response)) {
      {'healthy': true} => const Healthy(),
      {
        'healthy': false,
        'reason': final String reason,
        'hint': final String hint,
      } =>
        Unhealthy(reason: reason, hint: hint),
      _ => throw _unexpectedResponse,
    };
  }

  @override
  Stream<List<Device>> watchDevices() => _DeviceStream(this).stream;

  @override
  Future<List<DeviceDisplay>> fetchDeviceDisplays(String serial) async {
    final url = baseUrl.replace(pathSegments: ['devices', serial, 'displays']);
    return _parse(await _send(client.get(url)), DeviceDisplay.parseList);
  }

  @override
  Future<List<DeviceApp>> fetchDeviceApps(String serial) async {
    final url = baseUrl.replace(pathSegments: ['devices', serial, 'apps']);
    final response = await _send(client.get(url), timeout: _appsTimeout);
    return _parse(response, DeviceApp.parseList);
  }

  @override
  Future<Map<String, Uint8List>> fetchAppIcons(
    String serial,
    List<String> packages,
  ) async {
    final url = baseUrl.replace(
      pathSegments: ['devices', serial, 'apps', 'icons'],
    );
    final response = await _send(
      client.post(
        url,
        headers: {
          'content-type': 'application/json',
          'x-descpy-app-icons': '1',
        },
        body: jsonEncode({'packages': packages}),
      ),
    );
    if (response.bodyBytes.length > _maxIconResponseBytes) {
      throw _unexpectedResponse;
    }
    return _parse(response, (body) {
      if (body case {'icons': final Map<String, Object?> icons}) {
        return {
          for (final package in packages)
            if (_decodeAppIcon(icons[package]) case final Uint8List png)
              package: png,
        };
      }
      throw const FormatException('invalid app icons response');
    });
  }

  static const _maxIconBytes = 20 * 1024;
  static const _maxEncodedIconBytes = 4 * ((_maxIconBytes + 2) ~/ 3);
  static const _maxIconResponseBytes =
      maxAppIconBatch * (_maxEncodedIconBytes + 265) + 256;
  static const _png64Header = [
    137,
    80,
    78,
    71,
    13,
    10,
    26,
    10,
    0,
    0,
    0,
    13,
    73,
    72,
    68,
    82,
    0,
    0,
    0,
    64,
    0,
    0,
    0,
    64,
  ];

  Uint8List? _decodeAppIcon(Object? icon) {
    if (icon is! String || icon.length > _maxEncodedIconBytes) return null;
    try {
      final png = base64Decode(icon);
      if (png.length > _maxIconBytes || png.length < _png64Header.length) {
        return null;
      }
      for (var i = 0; i < _png64Header.length; i++) {
        if (png[i] != _png64Header[i]) return null;
      }
      return png;
    } on FormatException {
      return null;
    }
  }

  @override
  Future<void> runApp({required String serial, required String package}) async {
    await _send(
      client.post(
        baseUrl.resolve('/apps/run'),
        headers: {'content-type': 'application/json'},
        body: jsonEncode({'serial': serial, 'package': package}),
      ),
      timeout: _appsTimeout,
    );
  }

  @override
  Future<MirrorSettings> fetchMirrorSettings() async {
    final response = await _send(
      client.get(baseUrl.resolve('/mirror/settings')),
    );
    return _parse(response, MirrorSettings.fromJson);
  }

  @override
  Future<void> runMirror({
    required String serial,
    required MirrorSettings settings,
  }) async {
    await _send(
      client.post(
        baseUrl.resolve('/mirror/run'),
        headers: {'content-type': 'application/json'},
        body: jsonEncode(settings.toRunJson(serial)),
      ),
    );
  }

  @override
  Future<DexSettings> fetchDexSettings() async {
    final response = await _send(client.get(baseUrl.resolve('/dex/settings')));
    return _parse(response, DexSettings.fromJson);
  }

  @override
  Future<void> runDex({
    required String serial,
    required DexSettings settings,
  }) async {
    await _send(
      client.post(
        baseUrl.resolve('/dex/run'),
        headers: {'content-type': 'application/json'},
        body: jsonEncode(settings.toRunJson(serial)),
      ),
    );
  }

  @override
  Future<CameraSettings> fetchCameraSettings() async {
    final response = await _send(
      client.get(baseUrl.resolve('/camera/settings')),
    );
    return _parse(response, CameraSettings.fromJson);
  }

  @override
  Future<void> runCamera({
    required String serial,
    required CameraSettings settings,
  }) async {
    await _send(
      client.post(
        baseUrl.resolve('/camera/run'),
        headers: {'content-type': 'application/json'},
        body: jsonEncode(settings.toRunJson(serial)),
      ),
      timeout: _cameraTimeout,
    );
  }

  T _parse<T>(http.Response response, T Function(Object? body) parse) {
    try {
      return parse(_decodeObject(response));
    } on FormatException {
      throw _unexpectedResponse;
    }
  }

  List<Device> _parseDevices(Object? body) {
    final devices = switch (body) {
      {'devices': final List<Object?> items} => [
        for (final item in items) _parseDevice(item),
      ],
      _ => throw _unexpectedResponse,
    };
    // Rows are keyed by serial, so a repeated one can't be shown.
    final serials = {for (final device in devices) device.serial};
    if (serials.length != devices.length) throw _unexpectedResponse;
    return devices;
  }

  Device _parseDevice(Object? item) {
    if (item is! Map<String, Object?>) throw _unexpectedResponse;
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
    throw _unexpectedResponse;
  }

  Future<http.Response> _send(
    Future<http.Response> request, {
    Duration? timeout,
  }) async {
    final http.Response response;
    try {
      response = await request.timeout(timeout ?? this.timeout);
    } on http.ClientException {
      throw const SidecarUnreachableException();
    } on TimeoutException {
      throw const SidecarUnreachableException();
    }
    if (response.statusCode >= 200 && response.statusCode < 300) {
      return response;
    }
    throw SidecarResponseException(_errorMessage(response));
  }

  String _errorMessage(http.Response response) {
    if (_decodeObject(response) case {'detail': final String detail}) {
      return detail;
    }
    return 'sidecar returned HTTP ${response.statusCode}';
  }

  /// Returns null when the body is not a JSON object.
  Map<String, Object?>? _decodeObject(http.Response response) {
    try {
      final decoded = jsonDecode(response.body);
      return decoded is Map<String, Object?> ? decoded : null;
    } on FormatException {
      return null;
    }
  }
}

/// One `GET /devices/events` connection, read as server-sent events.
///
/// Only `data:` lines and the blank lines that end events matter; comments and
/// other fields only show that the connection is alive.
class _DeviceStream {
  _DeviceStream(this._api) {
    _controller = StreamController(onListen: _open, onCancel: _close);
  }

  final HttpSidecarApi _api;
  late final StreamController<List<Device>> _controller;
  final _abort = Completer<void>();
  StreamSubscription<String>? _lines;
  Timer? _silence;
  final _data = <String>[];

  Stream<List<Device>> get stream => _controller.stream;

  Future<void> _open() async {
    final request = http.AbortableRequest(
      'GET',
      _api.baseUrl.resolve('/devices/events'),
      abortTrigger: _abort.future,
    )..headers['accept'] = 'text/event-stream';
    final http.StreamedResponse response;
    try {
      response = await _api.client.send(request).timeout(_api.timeout);
      // A timeout, a refused or broken connection, or any other I/O failure.
    } on Exception {
      return _fail(const SidecarUnreachableException());
    }
    // Cancelled or failed meanwhile: the abort trigger ends the response.
    if (_abort.isCompleted) return;
    if (response.statusCode < 200 || response.statusCode >= 300) {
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
            FormatException() => HttpSidecarApi._unexpectedResponse,
            _ => const SidecarUnreachableException(),
          }),
          onDone: _end,
        );
  }

  Future<void> _failWith(http.StreamedResponse streamed) async {
    try {
      final response = await http.Response.fromStream(streamed)
          .timeout(_api.timeout);
      _fail(SidecarResponseException(_api._errorMessage(response)));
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
      _controller.add(_api._parseDevices(jsonDecode(text)));
    } on FormatException {
      _fail(HttpSidecarApi._unexpectedResponse);
    } on SidecarResponseException catch (error) {
      _fail(error);
    }
  }

  void _resetSilence() {
    _silence?.cancel();
    _silence = Timer(
      _api.silenceLimit,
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
