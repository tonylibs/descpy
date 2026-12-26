import 'package:equatable/equatable.dart';

/// How big the window of an app is when it opens.
enum StartingSize { phone, tablet, fullHd, quadHd }

/// What happens to the app when its window is closed.
enum OnClose { close, move }

/// Whether an app that is running already goes on or starts again.
enum OnOpen { resume, restart }

/// Where the on-screen keyboard shows up.
enum TemplateKeyboard { phone, window }

enum TemplateQuality { best, balanced, low }

/// How an app opens. The defaults are those of the Default template.
class TemplateSettings extends Equatable {
  const TemplateSettings({
    this.startingSize = StartingSize.phone,
    this.onClose = OnClose.close,
    this.onOpen = OnOpen.resume,
    this.keyboard = TemplateKeyboard.phone,
    this.audio = true,
    this.quality = TemplateQuality.best,
  });

  final StartingSize startingSize;
  final OnClose onClose;
  final OnOpen onOpen;
  final TemplateKeyboard keyboard;
  final bool audio;
  final TemplateQuality quality;

  TemplateSettings copyWith({
    StartingSize? startingSize,
    OnClose? onClose,
    OnOpen? onOpen,
    TemplateKeyboard? keyboard,
    bool? audio,
    TemplateQuality? quality,
  }) => TemplateSettings(
    startingSize: startingSize ?? this.startingSize,
    onClose: onClose ?? this.onClose,
    onOpen: onOpen ?? this.onOpen,
    keyboard: keyboard ?? this.keyboard,
    audio: audio ?? this.audio,
    quality: quality ?? this.quality,
  );

  @override
  List<Object?> get props => [
    startingSize,
    onClose,
    onOpen,
    keyboard,
    audio,
    quality,
  ];
}

/// Named settings for opening apps.
class AppTemplate extends Equatable {
  const AppTemplate({
    required this.id,
    required this.name,
    required this.settings,
    this.isBuiltIn = false,
  });

  /// The Default template. Known without the sidecar, so that apps can always be
  /// opened.
  static const builtIn = AppTemplate(
    id: 0,
    name: 'Default',
    settings: TemplateSettings(),
    isBuiltIn: true,
  );

  final int id;
  final String name;
  final TemplateSettings settings;

  /// Whether it is Default, which can't be changed or deleted.
  final bool isBuiltIn;

  @override
  List<Object?> get props => [id, name, settings, isBuiltIn];
}
