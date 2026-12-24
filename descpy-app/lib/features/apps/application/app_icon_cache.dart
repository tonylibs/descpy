import 'dart:async';
import 'dart:typed_data';

import 'package:descpy_app/features/apps/domain/apps_repository.dart';

/// The launcher icons of one list of apps, in memory. They are requested in batches.
class AppIconCache {
  AppIconCache(this._repository, this._serial);

  static const _maxCached = 128;
  static const _maxPending = 96;

  final AppsRepository _repository;
  final String _serial;
  final _icons = <String, Uint8List?>{};
  final _requests = <String, Completer<Uint8List?>>{};
  Timer? _start;
  var _active = false;
  var _disposed = false;

  /// The icons that were found, by package.
  Map<String, Uint8List> get found => {
    for (final MapEntry(key: package, value: png) in _icons.entries)
      package: ?png,
  };

  /// The icon of [package], or null if there is none.
  Future<Uint8List?> read(String package) {
    if (_icons.containsKey(package)) {
      final png = _icons.remove(package);
      _icons[package] = png;
      return Future.value(png);
    }
    final waiting = _requests[package];
    if (waiting != null) return waiting.future;
    if (_disposed || _requests.length >= _maxPending) return Future.value();
    final request = _requests[package] = Completer();
    if (!_active) {
      _active = true;
      // Not a microtask, which could run between the requests of one frame.
      _start = Timer(Duration.zero, _flush);
    }
    return request.future;
  }

  Future<void> _flush() async {
    try {
      while (!_disposed && _requests.isNotEmpty) {
        final packages = _requests.keys.take(maxAppIconBatch).toList();
        Map<String, Uint8List> found;
        try {
          found = await _repository.fetchAppIcons(_serial, packages);
        } on Exception {
          found = const {};
        }
        if (_disposed) return;
        for (final package in packages) {
          final png = found[package];
          if (_icons.length >= _maxCached) _icons.remove(_icons.keys.first);
          _icons[package] = png;
          _requests.remove(package)!.complete(png);
        }
      }
    } finally {
      _finishPending();
      _active = false;
    }
  }

  void dispose() {
    _disposed = true;
    _start?.cancel();
    _icons.clear();
    _finishPending();
  }

  void _finishPending() {
    for (final pending in _requests.values) {
      pending.complete(null);
    }
    _requests.clear();
  }
}
