import 'dart:async';
import 'dart:typed_data';

import 'package:descpy_app/di/dependencies.dart';
import 'package:descpy_app/features/apps/apps_providers.dart';
import 'package:descpy_app/features/apps/domain/apps_repository.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

typedef AppIconKey = ({String serial, String package});

/// Creates one in-memory cache for each device's currently loaded list. Cache
/// entries and pending work are dropped when that list is replaced.
final appIconCacheProvider = Provider.autoDispose.family<AppIconCache, String>((
  ref,
  serial,
) {
  ref.watch(savedAppsProvider.select((lists) => lists[serial]));
  final batch = AppIconCache(ref.watch(appsRepositoryProvider), serial);
  ref.onDispose(batch.dispose);
  return batch;
});

final appIconProvider = FutureProvider.autoDispose
    .family<Uint8List?, AppIconKey>(
      (ref, key) =>
          ref.watch(appIconCacheProvider(key.serial)).read(key.package),
    );

class AppIconCache {
  AppIconCache(this._repository, this._serial);

  static const _maxCached = 128;
  static const _maxPending = 96;

  final AppsRepository _repository;
  final String _serial;
  final _icons = <String, Uint8List?>{};
  final _requests = <String, Completer<Uint8List?>>{};
  var _active = false;
  var _disposed = false;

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
      scheduleMicrotask(_flush);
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
