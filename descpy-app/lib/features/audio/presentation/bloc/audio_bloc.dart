import 'package:bloc_concurrency/bloc_concurrency.dart';
import 'package:descpy_app/core/application/device_monitor.dart';
import 'package:descpy_app/core/application/health_monitor.dart';
import 'package:descpy_app/core/application/watch_run_target.dart';
import 'package:descpy_app/core/domain/device.dart';
import 'package:descpy_app/core/domain/run_target.dart';
import 'package:descpy_app/core/domain/sidecar_exception.dart';
import 'package:descpy_app/core/presentation/launch_status.dart';
import 'package:descpy_app/features/audio/domain/audio_repository.dart';
import 'package:descpy_app/features/audio/domain/sound_status.dart';
import 'package:equatable/equatable.dart';
import 'package:flutter_bloc/flutter_bloc.dart';

part 'audio_event.dart';
part 'audio_state.dart';

/// How long to wait before following the sound again after a failure.
const soundReconnectDelay = Duration(seconds: 1);

/// The sound of the target device, as the sidecar reports it, and turning it on
/// and off. The sidecar owns the sound, so it goes on while this mode is closed.
class AudioBloc extends Bloc<AudioEvent, AudioState> {
  AudioBloc({
    required this._repository,
    required this._health,
    required this._devices,
  }) : super(const AudioState()) {
    on<AudioOpened>(_onOpened);
    on<AudioClosed>((_, emit) {
      _isOpen = false;
      _moveTo(const RunTarget(), emit);
    });
    // Ends the older connection.
    on<_FollowRequested>(_onFollowRequested, transformer: restartable());
    on<AudioStartRequested>(_onStartRequested);
    on<AudioStopRequested>(_onStopRequested);
    // In the order of the clicks.
    on<AudioButtonPressed>(_onButtonPressed, transformer: sequential());
  }

  final AudioRepository _repository;
  final HealthMonitor _health;
  final DeviceMonitor _devices;

  var _isOpen = false;

  /// Whether the target is followed, which goes on while the mode is closed.
  var _isFollowingTarget = false;

  /// Changes with every start and stop and when another phone is shown, so that an
  /// older request notices that it is outdated.
  var _attempt = 0;

  /// The starts without an answer, by serial.
  final _pendingStarts = <String, Future<void>>{};

  Future<void> _onOpened(AudioOpened event, Emitter<AudioState> emit) async {
    _isOpen = true;
    _moveTo(currentRunTarget(_health, _devices), emit);
    if (_isFollowingTarget) return;
    _isFollowingTarget = true;
    await emit.onEach(
      watchRunTarget(_health, _devices),
      onData: (target) {
        if (_isOpen) _moveTo(target, emit);
      },
    );
  }

  void _moveTo(RunTarget next, Emitter<AudioState> emit) {
    final last = state;
    final device = next.device ?? last.device;
    final isSameSound =
        device?.serial == last.device?.serial &&
        next.isHealthy == last.target.isHealthy;
    if (isSameSound) return emit(last.copyWith(target: next, device: device));
    _attempt++;
    emit(AudioState(target: next, device: device));
    add(const _FollowRequested());
  }

  Future<void> _onFollowRequested(
    _FollowRequested event,
    Emitter<AudioState> emit,
  ) async {
    final AudioState(:target, :device) = state;
    if (!target.isHealthy || device == null) return;
    // Asks for one health check per interruption, not one per try.
    var isInterrupted = false;
    void interrupt() {
      if (!isInterrupted) _health.check();
      isInterrupted = true;
    }

    while (!emit.isDone) {
      await emit.onEach(
        _repository.watchSound(device.serial),
        onData: (sound) {
          final wasInterrupted = isInterrupted;
          isInterrupted = false;
          emit(
            state.copyWith(
              sound: () => sound,
              // Every event after a start tells what came of it.
              isStarting: false,
              error: wasInterrupted ? () => null : null,
            ),
          );
        },
        // What is shown stays while only the connection is lost.
        onError: (error, stackTrace) {
          interrupt();
          if (error is SidecarUnreachableException) return;
          if (error is! SidecarException) addError(error, stackTrace);
          emit(state.copyWith(error: () => launchErrorMessage(error)));
        },
      );
      if (emit.isDone) return;
      interrupt();
      // Unlike a delayed future, this leaves no timer behind when it is cancelled.
      await emit.onEach(
        Stream<void>.periodic(soundReconnectDelay).take(1),
        onData: (_) {},
      );
    }
  }

  Future<void> _onStartRequested(
    AudioStartRequested event,
    Emitter<AudioState> emit,
  ) async {
    final device = state.target.device;
    if (!state.canStart || device == null) return;
    final attempt = ++_attempt;
    emit(state.copyWith(isStarting: true, error: () => null));
    final start = _repository.startAudio(device.serial);
    _pendingStarts[device.serial] = start;
    try {
      await start;
      // The followed sound shows the rest.
    } on Object catch (error, stackTrace) {
      if (attempt != _attempt || emit.isDone) return;
      emit(state.copyWith(isStarting: false));
      _onFailure(error, stackTrace, emit);
    } finally {
      if (identical(_pendingStarts[device.serial], start)) {
        _pendingStarts.remove(device.serial)?.ignore();
      }
    }
  }

  Future<void> _onStopRequested(
    AudioStopRequested event,
    Emitter<AudioState> emit,
  ) async {
    final device = state.device;
    if (!state.canStop || device == null) return;
    final attempt = ++_attempt;
    emit(
      state.copyWith(isStarting: false, isStopping: true, error: () => null),
    );
    // A stop that overtakes the start would leave the sound on.
    await _pendingStarts[device.serial]?.then((_) {}, onError: (_) {});
    try {
      await _repository.stopAudio(device.serial);
      if (attempt != _attempt || emit.isDone) return;
      emit(state.copyWith(isStopping: false));
    } on Object catch (error, stackTrace) {
      if (attempt != _attempt || emit.isDone) return;
      emit(state.copyWith(isStopping: false));
      _onFailure(error, stackTrace, emit);
    }
  }

  Future<void> _onButtonPressed(
    AudioButtonPressed event,
    Emitter<AudioState> emit,
  ) async {
    bool isOutdated() => emit.isDone || state.device?.serial != event.serial;
    try {
      await _repository.pressMediaButton(event.serial, event.button);
      if (!isOutdated()) emit(state.copyWith(error: () => null));
    } on Object catch (error, stackTrace) {
      if (!isOutdated()) _onFailure(error, stackTrace, emit);
    }
  }

  void _onFailure(
    Object error,
    StackTrace stackTrace,
    Emitter<AudioState> emit,
  ) {
    emit(state.copyWith(error: () => launchErrorMessage(error)));
    if (error is! SidecarException) addError(error, stackTrace);
    _health.check();
  }
}
