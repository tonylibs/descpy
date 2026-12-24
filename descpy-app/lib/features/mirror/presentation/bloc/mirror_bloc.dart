import 'package:bloc_concurrency/bloc_concurrency.dart';
import 'package:descpy_app/core/application/device_monitor.dart';
import 'package:descpy_app/core/application/health_monitor.dart';
import 'package:descpy_app/core/application/watch_run_target.dart';
import 'package:descpy_app/core/domain/run_target.dart';
import 'package:descpy_app/core/domain/sidecar_exception.dart';
import 'package:descpy_app/core/presentation/launch_status.dart';
import 'package:descpy_app/core/presentation/load_status.dart';
import 'package:descpy_app/features/mirror/domain/device_display.dart';
import 'package:descpy_app/features/mirror/domain/mirror_draft.dart';
import 'package:descpy_app/features/mirror/domain/mirror_repository.dart';
import 'package:descpy_app/features/mirror/domain/mirror_settings.dart';
import 'package:equatable/equatable.dart';
import 'package:flutter_bloc/flutter_bloc.dart';

part 'mirror_event.dart';
part 'mirror_state.dart';

/// The settings of Mirror, and running it on the target device.
class MirrorBloc extends Bloc<MirrorEvent, MirrorState> {
  MirrorBloc({
    required this._repository,
    required this._health,
    required this._devices,
  }) : super(const MirrorState()) {
    on<MirrorOpened>(_onOpened);
    on<MirrorClosed>((_, emit) {
      _isOpen = false;
      // Without a target, everything but the edits is dropped.
      _moveTo(const RunTarget(), emit);
    });
    // A newer request ends the older one, whose result is then ignored.
    on<MirrorSettingsRequested>(
      _onSettingsRequested,
      transformer: restartable(),
    );
    on<MirrorDisplaysRequested>(
      _onDisplaysRequested,
      transformer: restartable(),
    );
    on<MirrorEdited>(
      (event, emit) =>
          emit(state.copyWith(draft: state.draft.merge(event.changes))),
    );
    on<MirrorRunRequested>(_onRunRequested);
  }

  final MirrorRepository _repository;
  final HealthMonitor _health;
  final DeviceMonitor _devices;

  var _isOpen = false;

  /// Whether the target is followed, which goes on while the mode is closed.
  var _isFollowing = false;

  /// Changes with every launch and whenever the last one is forgotten, so that an
  /// older launch notices that it is outdated.
  var _attempt = 0;

  /// The device whose displays were requested last.
  String? _displaysSerial;

  Future<void> _onOpened(MirrorOpened event, Emitter<MirrorState> emit) async {
    _isOpen = true;
    _moveTo(currentRunTarget(_health, _devices), emit);
    if (_isFollowing) return;
    _isFollowing = true;
    await emit.onEach(
      watchRunTarget(_health, _devices),
      onData: (target) {
        if (_isOpen) _moveTo(target, emit);
      },
    );
  }

  void _moveTo(RunTarget next, Emitter<MirrorState> emit) {
    final last = state.target;
    final isOtherDevice = next.device?.serial != last.device?.serial;
    final forgetsLaunch = isOtherDevice || next.canMirror != last.canMirror;
    if (forgetsLaunch) _attempt++;
    emit(
      state.copyWith(target: next, launch: forgetsLaunch ? () => null : null),
    );
    if (next.isHealthy != last.isHealthy) add(const MirrorSettingsRequested());
    if (isOtherDevice) add(const MirrorDisplaysRequested());
  }

  Future<void> _onSettingsRequested(
    MirrorSettingsRequested event,
    Emitter<MirrorState> emit,
  ) async {
    final isWanted = state.target.isHealthy;
    emit(
      state.copyWith(
        settingsStatus: isWanted ? LoadStatus.loading : LoadStatus.none,
        saved: () => null,
      ),
    );
    if (!isWanted) return;
    try {
      final saved = await _repository.fetchMirrorSettings();
      emit(
        state.copyWith(settingsStatus: LoadStatus.loaded, saved: () => saved),
      );
    } on Object catch (error, stackTrace) {
      if (emit.isDone) return;
      emit(state.copyWith(settingsStatus: LoadStatus.failed));
      _onLoadFailed(error, stackTrace);
    }
  }

  Future<void> _onDisplaysRequested(
    MirrorDisplaysRequested event,
    Emitter<MirrorState> emit,
  ) async {
    final serial = state.target.device?.serial;
    final isSameDevice = serial == _displaysSerial;
    _displaysSerial = serial;
    emit(
      state.copyWith(
        displaysStatus: serial == null ? LoadStatus.none : LoadStatus.loading,
        displays: isSameDevice ? null : const [DeviceDisplay.main],
      ),
    );
    if (serial == null) return;
    try {
      final displays = await _repository.fetchDeviceDisplays(serial);
      emit(
        state.copyWith(displaysStatus: LoadStatus.loaded, displays: displays),
      );
    } on Object catch (error, stackTrace) {
      if (emit.isDone) return;
      emit(
        state.copyWith(
          displaysStatus: LoadStatus.failed,
          displays: const [DeviceDisplay.main],
        ),
      );
      _onLoadFailed(error, stackTrace);
    }
  }

  void _onLoadFailed(Object error, StackTrace stackTrace) {
    if (error is SidecarException) {
      // The service may have stopped, or a component may have broken.
      _health.check();
    } else {
      addError(error, stackTrace);
    }
  }

  Future<void> _onRunRequested(
    MirrorRunRequested event,
    Emitter<MirrorState> emit,
  ) async {
    final MirrorState(:target, :settings) = state;
    final device = target.device;
    if (!target.canMirror || device == null || settings == null) return;
    if (state.launch is LaunchRunning) return;
    final attempt = ++_attempt;
    emit(state.copyWith(launch: () => const LaunchRunning()));
    LaunchStatus result = const LaunchSucceeded();
    try {
      await _repository.runMirror(serial: device.serial, settings: settings);
    } on Object catch (error, stackTrace) {
      if (attempt != _attempt || emit.isDone) return;
      result = LaunchFailed.from(error);
      if (error is! SidecarException) addError(error, stackTrace);
    }
    if (attempt != _attempt || emit.isDone) return;
    emit(state.copyWith(launch: () => result));
    if (result is LaunchFailed) _health.check();
  }
}
