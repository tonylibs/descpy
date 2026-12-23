import 'dart:async';

import 'package:descpy_app/core/api/sidecar_api.dart';
import 'package:descpy_app/core/api/sidecar_api_provider.dart';
import 'package:descpy_app/core/domain/device.dart';
import 'package:descpy_app/core/domain/sidecar_exception.dart';
import 'package:descpy_app/core/health/health_providers.dart';
import 'package:descpy_app/features/mirror/domain/device_display.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

/// How long to wait before following the devices again after a failure.
const deviceReconnectDelay = Duration(seconds: 1);

/// The latest device list, and whether updates have stopped for now.
@immutable
class DeviceList {
  const DeviceList(this.devices, {this.isReconnecting = false});

  final List<Device> devices;

  /// The connection was lost; [devices] is the last list and may be outdated.
  final bool isReconnecting;
}

/// The attached devices, kept up to date by the sidecar. Invalidate it to start
/// over, as the refresh button does.
///
/// Watch it only while `isHealthyProvider` is true. It is disposed otherwise,
/// which closes the connection and stops reconnecting.
final devicesProvider = StreamProvider.autoDispose<DeviceList>((ref) {
  final follower = _DeviceFollower(
    ref.watch(sidecarApiProvider),
    checkHealth: () {
      // The service may have stopped, or a component may have broken.
      if (ref.mounted) ref.invalidate(healthProvider);
    },
  );
  ref.onDispose(follower.dispose);
  return follower.stream;
});

/// Follows the device stream and reconnects whenever it ends.
///
/// Without a list yet, or when the sidecar reports an error, the result is an
/// error, and health is checked once per series of failures. With a list, a lost
/// connection keeps that list and marks it as reconnecting.
class _DeviceFollower {
  _DeviceFollower(this._api, {required this.checkHealth}) {
    _connect();
  }

  final SidecarApi _api;
  final void Function() checkHealth;
  final _output = StreamController<DeviceList>();
  StreamSubscription<List<Device>>? _connection;
  Timer? _retry;
  List<Device>? _shown;
  var _isReconnecting = false;
  var _hasCheckedHealth = false;

  Stream<DeviceList> get stream => _output.stream;

  void _connect() {
    var hasEnded = false;
    void end(Object error) {
      if (hasEnded) return;
      hasEnded = true;
      _connection = null;
      _onFailure(error);
    }

    _connection = _api.watchDevices().listen(
      _onDevices,
      onError: end,
      onDone: () => end(const SidecarUnreachableException()),
      cancelOnError: true,
    );
  }

  void _onDevices(List<Device> devices) {
    _shown = devices;
    _isReconnecting = false;
    _hasCheckedHealth = false;
    _output.add(DeviceList(devices));
  }

  void _onFailure(Object error) {
    final shown = _shown;
    if (error is SidecarUnreachableException && shown != null) {
      if (!_isReconnecting) {
        _isReconnecting = true;
        _output.add(DeviceList(shown, isReconnecting: true));
      }
    } else {
      _shown = null;
      _output.addError(error);
      if (!_hasCheckedHealth) {
        _hasCheckedHealth = true;
        checkHealth();
      }
    }
    _retry = Timer(deviceReconnectDelay, _connect);
  }

  void dispose() {
    _retry?.cancel();
    unawaited(_connection?.cancel());
    unawaited(_output.close());
  }
}

/// The serial the user chose, while that device stays listed as ready.
///
/// It is cleared for good when the device is unplugged, stops being ready or the
/// list fails, and kept while reconnecting or refreshing.
final selectedSerialProvider =
    NotifierProvider.autoDispose<SelectedSerialNotifier, String?>(
      SelectedSerialNotifier.new,
    );

class SelectedSerialNotifier extends Notifier<String?> {
  @override
  String? build() {
    ref.listen(devicesProvider, (_, devices) {
      if (state case final serial? when !_isStillReady(devices, serial)) {
        state = null;
      }
    });
    return null;
  }

  void select(Device device) => state = device.serial;

  static bool _isStillReady(AsyncValue<DeviceList> devices, String serial) {
    return switch (devices) {
      // Comes first: a failed load still carries the previous list.
      AsyncValue(hasError: true) => false,
      AsyncData(value: DeviceList(:final devices)) => devices.any(
        (device) => device.isReady && device.serial == serial,
      ),
      // Loading after a refresh: wait for the new list.
      _ => true,
    };
  }
}

/// The attached devices that are ready; none while they can't be loaded.
final readyDevicesProvider = Provider.autoDispose<List<Device>>((ref) {
  final devices = switch (ref.watch(devicesProvider)) {
    // Comes first: a failed load still carries the previous list.
    AsyncValue(hasError: true) => const <Device>[],
    AsyncValue(:final value) => value?.devices ?? const <Device>[],
  };
  return [...devices.where((device) => device.isReady)];
});

/// The chosen device while it is attached and ready, otherwise null.
final selectedDeviceProvider = Provider.autoDispose<Device?>((ref) {
  final serial = ref.watch(selectedSerialProvider);
  return ref
      .watch(readyDevicesProvider)
      .where((device) => device.serial == serial)
      .firstOrNull;
});

/// The device to run something on: the chosen one, or the only ready one.
final targetDeviceProvider = Provider.autoDispose<Device?>(
  (ref) =>
      ref.watch(selectedDeviceProvider) ??
      ref.watch(readyDevicesProvider).singleOrNull,
);

/// Active displays of one device. Invalidate to ask the device again.
final deviceDisplaysProvider = FutureProvider.autoDispose
    .family<List<DeviceDisplay>, String>((ref, serial) async {
      try {
        return await ref.watch(sidecarApiProvider).fetchDeviceDisplays(serial);
      } on SidecarException {
        if (ref.mounted) ref.invalidate(healthProvider);
        rethrow;
      }
    });
