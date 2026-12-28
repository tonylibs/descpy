import 'dart:typed_data';

import 'package:bloc_concurrency/bloc_concurrency.dart';
import 'package:descpy_app/core/application/device_monitor.dart';
import 'package:descpy_app/core/application/health_monitor.dart';
import 'package:descpy_app/core/application/watch_run_target.dart';
import 'package:descpy_app/core/domain/device.dart';
import 'package:descpy_app/core/domain/run_target.dart';
import 'package:descpy_app/core/domain/sidecar_exception.dart';
import 'package:descpy_app/core/presentation/load_status.dart';
import 'package:descpy_app/features/apps/application/app_icon_cache.dart';
import 'package:descpy_app/features/apps/domain/app_template.dart';
import 'package:descpy_app/features/apps/domain/apps_repository.dart';
import 'package:descpy_app/features/apps/domain/device_app.dart';
import 'package:equatable/equatable.dart';
import 'package:flutter_bloc/flutter_bloc.dart';

part 'apps_event.dart';
part 'apps_state.dart';

/// How long an app counts as opening at least. The sidecar answers before the
/// window is there, and can't tell when it is, so this is an estimate. Without
/// it, users would click again and get a second window.
const minOpeningTime = Duration(seconds: 3);

/// The apps of the shown device with their icons, and opening them.
class AppsBloc extends Bloc<AppsEvent, AppsState> {
  AppsBloc({
    required this._repository,
    required this._health,
    required this._devices,
  }) : super(const AppsState()) {
    on<AppsOpened>(_onOpened);
    on<AppsClosed>((_, emit) {
      _isOpen = false;
      _show(const RunTarget(), null, emit);
    });
    // A newer request ends the older one, whose result is then ignored.
    on<AppsRefreshRequested>(_onRefreshRequested, transformer: restartable());
    on<AppOpenRequested>(_onOpenRequested);
    on<AppIconRequested>(_onIconRequested);
  }

  final AppsRepository _repository;
  final HealthMonitor _health;
  final DeviceMonitor _devices;

  var _isOpen = false;

  /// Whether the target is followed, which goes on while Apps is closed.
  var _isFollowing = false;

  /// Changes whenever the launches are forgotten, so that an older launch notices
  /// that it is outdated.
  var _launches = 0;

  /// The icons of the shown list. Null while apps can't be opened.
  AppIconCache? _iconCache;

  Future<void> _onOpened(AppsOpened event, Emitter<AppsState> emit) async {
    _isOpen = true;
    _follow(currentRunTarget(_health, _devices), emit);
    if (_isFollowing) return;
    _isFollowing = true;
    await emit.onEach(
      watchRunTarget(_health, _devices),
      onData: (target) {
        if (_isOpen) _follow(target, emit);
      },
    );
  }

  void _follow(RunTarget next, Emitter<AppsState> emit) {
    final last = state.shownDevice;
    final shown = switch (next) {
      // The devices aren't known now.
      RunTarget(canMirror: false) => last,
      RunTarget(:final device?) => device,
      RunTarget(mustSelect: true) => null,
      _ => last,
    };
    _show(next, shown, emit);
  }

  void _show(RunTarget target, Device? device, Emitter<AppsState> emit) {
    final next = state.copyWith(target: target, shownDevice: () => device);
    final isSame =
        next.canOpen == state.canOpen &&
        device?.serial == state.shownDevice?.serial;
    if (isSame) return emit(next);
    _launches++;
    _renewIcons(next.canOpen ? device : null);
    emit(
      next.copyWith(
        listStatus: next.canOpen ? LoadStatus.loading : LoadStatus.none,
        opening: const {},
        failed: () => null,
        icons: const {},
        iconVersion: state.iconVersion + 1,
      ),
    );
    add(const AppsRefreshRequested());
  }

  /// Drops all icons, also those that are still loading.
  void _renewIcons(Device? device) {
    _iconCache?.dispose();
    _iconCache = device == null
        ? null
        : AppIconCache(_repository, device.serial);
  }

  Future<void> _onRefreshRequested(
    AppsRefreshRequested event,
    Emitter<AppsState> emit,
  ) async {
    final device = state.shownDevice;
    if (device == null || !state.canOpen) return;
    // The device may have changed just now, before the next request ends this one.
    bool isOutdated() =>
        emit.isDone ||
        !state.canOpen ||
        state.shownDevice?.serial != device.serial;
    emit(state.copyWith(listStatus: LoadStatus.loading));
    try {
      final apps = await _repository.fetchDeviceApps(device.serial);
      if (isOutdated()) return;
      _renewIcons(device);
      emit(
        state.copyWith(
          lists: {...state.lists, device.serial: List.unmodifiable(apps)},
          listStatus: LoadStatus.loaded,
          icons: const {},
          iconVersion: state.iconVersion + 1,
        ),
      );
    } on Object catch (error, stackTrace) {
      if (isOutdated()) return;
      emit(state.copyWith(listStatus: LoadStatus.failed));
      if (error is SidecarException) {
        // The service may have stopped, or a component may have broken.
        _health.check();
      } else {
        addError(error, stackTrace);
      }
    }
  }

  Future<void> _onOpenRequested(
    AppOpenRequested event,
    Emitter<AppsState> emit,
  ) async {
    final app = event.app;
    final device = state.shownDevice;
    if (device == null || !state.canOpen || state.isOpening(app)) return;
    final launches = _launches;
    bool isOutdated() => launches != _launches || emit.isDone;

    emit(state.copyWith(opening: {...state.opening, app}, failed: () => null));
    final minimum = Future<void>.delayed(minOpeningTime);
    var hasFailed = false;
    try {
      await _repository.runApp(
        serial: device.serial,
        package: app.package,
        // Default needs none, and so works even if no templates can be loaded.
        templateId: event.template.isBuiltIn ? null : event.template.id,
      );
    } on Object catch (error, stackTrace) {
      if (isOutdated()) return;
      hasFailed = true;
      if (error is! SidecarException) addError(error, stackTrace);
      _health.check();
    }
    await minimum;
    if (isOutdated()) return;
    emit(
      state.copyWith(
        opening: {
          for (final other in state.opening)
            if (other.package != app.package) other,
        },
        failed: hasFailed ? () => AppLaunch(app, event.template) : null,
      ),
    );
  }

  Future<void> _onIconRequested(
    AppIconRequested event,
    Emitter<AppsState> emit,
  ) async {
    final cache = _iconCache;
    // Reading the icon of a sleeping app isn't possible.
    if (cache == null || event.app.isAsleep) return;
    final png = await cache.read(event.app.package);
    if (png == null || cache != _iconCache || emit.isDone) return;
    emit(state.copyWith(icons: cache.found));
  }

  @override
  Future<void> close() {
    _iconCache?.dispose();
    return super.close();
  }
}
