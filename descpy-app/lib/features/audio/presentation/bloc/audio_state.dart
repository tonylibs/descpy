part of 'audio_bloc.dart';

class AudioState extends Equatable {
  const AudioState({
    this.target = const RunTarget(),
    this.device,
    this.sound,
    this.isStarting = false,
    this.isStopping = false,
    this.error,
  });

  /// Where Audio can be turned on. Nowhere while the mode is closed.
  final RunTarget target;

  /// The phone whose sound is shown: the target, or the last one after that is
  /// gone, so that the user still learns why its sound ended.
  final Device? device;

  /// What the sidecar said last about [device]. Null until it said something.
  final SoundStatus? sound;

  /// Turning the sound on was asked for, and the sidecar hasn't reported it yet.
  final bool isStarting;

  /// Turning the sound off was asked for, and there is no answer yet.
  final bool isStopping;

  /// Why the last action or following the sound failed, for the user.
  final String? error;

  bool get isConnecting =>
      isStarting || sound?.state == SoundState.connecting && !isStopping;

  bool get isPlaying => sound?.state == SoundState.playing;

  bool get canStart =>
      target.canMirror &&
      target.device != null &&
      sound?.isOn == false &&
      !isStarting &&
      !isStopping;

  bool get canStop => (isStarting || (sound?.isOn ?? false)) && !isStopping;

  AudioState copyWith({
    RunTarget? target,
    Device? device,
    SoundStatus? Function()? sound,
    bool? isStarting,
    bool? isStopping,
    String? Function()? error,
  }) => AudioState(
    target: target ?? this.target,
    device: device ?? this.device,
    sound: sound == null ? this.sound : sound(),
    isStarting: isStarting ?? this.isStarting,
    isStopping: isStopping ?? this.isStopping,
    error: error == null ? this.error : error(),
  );

  @override
  List<Object?> get props => [
    target,
    device,
    sound,
    isStarting,
    isStopping,
    error,
  ];

  /// Keeps the track out of logs.
  @override
  bool get stringify => false;
}
