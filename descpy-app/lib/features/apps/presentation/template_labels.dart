import 'package:descpy_app/features/apps/domain/app_template.dart';
import 'package:descpy_app/features/apps/domain/template_draft.dart';

extension StartingSizeLabel on StartingSize {
  String get label => switch (this) {
    StartingSize.phone => 'Phone',
    StartingSize.tablet => 'Tablet',
    StartingSize.fullHd => '1080p',
    StartingSize.quadHd => '1440p',
  };
}

extension OnCloseLabel on OnClose {
  String get label => switch (this) {
    OnClose.close => 'Close app',
    OnClose.move => 'Move to phone',
  };
}

extension OnOpenLabel on OnOpen {
  String get label => switch (this) {
    OnOpen.resume => 'Resume',
    OnOpen.restart => 'Restart',
  };
}

extension TemplateKeyboardLabel on TemplateKeyboard {
  String get label => switch (this) {
    TemplateKeyboard.phone => 'Phone',
    TemplateKeyboard.window => 'PC window',
  };
}

extension TemplateQualityLabel on TemplateQuality {
  String get label => switch (this) {
    TemplateQuality.best => 'Best',
    TemplateQuality.balanced => 'Balanced',
    TemplateQuality.low => 'Low bandwidth',
  };

  String get _summary => switch (this) {
    TemplateQuality.best => 'Best quality',
    TemplateQuality.balanced => 'Balanced quality',
    TemplateQuality.low => 'Low bandwidth',
  };
}

extension TemplateSummary on TemplateSettings {
  /// What matters most about these settings, in one line.
  String get summary => [
    '${startingSize.label} size',
    audio ? 'Audio on' : 'Audio off',
    quality._summary,
  ].join(' · ');
}

extension TemplateNameErrorText on TemplateNameError {
  String get text => switch (this) {
    TemplateNameError.missing => 'Enter a name.',
    TemplateNameError.tooLong =>
      'Use at most $maxTemplateNameLength characters.',
    TemplateNameError.notAllowed => 'Use a name without special characters.',
    TemplateNameError.taken => 'A template with this name exists.',
  };
}
