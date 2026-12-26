import 'package:descpy_app/core/data/json_values.dart';
import 'package:descpy_app/features/apps/domain/app_template.dart';
import 'package:descpy_app/features/apps/domain/template_draft.dart';
import 'package:descpy_app/features/apps/domain/template_list.dart';

extension on StartingSize {
  String get apiValue => switch (this) {
    StartingSize.phone => 'phone',
    StartingSize.tablet => 'tablet',
    StartingSize.fullHd => '1080p',
    StartingSize.quadHd => '1440p',
  };
}

extension on OnClose {
  String get apiValue => switch (this) {
    OnClose.close => 'close',
    OnClose.move => 'move',
  };
}

extension on OnOpen {
  String get apiValue => switch (this) {
    OnOpen.resume => 'resume',
    OnOpen.restart => 'restart',
  };
}

extension on TemplateKeyboard {
  String get apiValue => switch (this) {
    TemplateKeyboard.phone => 'phone',
    TemplateKeyboard.window => 'window',
  };
}

extension on TemplateQuality {
  String get apiValue => switch (this) {
    TemplateQuality.best => 'best',
    TemplateQuality.balanced => 'balanced',
    TemplateQuality.low => 'low',
  };
}

TemplateList parseTemplates(Object? body) {
  if (body case {
    'templates': final List<Object?> items,
    'selected_id': final int selectedId,
  }) {
    final templates = [for (final item in items) parseTemplate(item)];
    final ids = {for (final template in templates) template.id};
    final isValid =
        ids.length == templates.length &&
        ids.contains(AppTemplate.builtIn.id) &&
        ids.contains(selectedId);
    if (isValid) {
      return TemplateList(templates: templates, selectedId: selectedId);
    }
  }
  throw const FormatException('invalid templates response');
}

AppTemplate parseTemplate(Object? item) {
  if (item case {
    'id': final int id,
    'name': final String name,
    'built_in': final bool isBuiltIn,
    'starting_size': final Object? startingSize,
    'on_close': final Object? onClose,
    'on_open': final Object? onOpen,
    'keyboard': final Object? keyboard,
    'audio': final bool audio,
    'quality': final Object? quality,
  }) {
    return AppTemplate(
      id: id,
      name: name,
      isBuiltIn: isBuiltIn,
      settings: TemplateSettings(
        startingSize: parseApiValue(
          startingSize,
          StartingSize.values,
          (it) => it.apiValue,
        ),
        onClose: parseApiValue(onClose, OnClose.values, (it) => it.apiValue),
        onOpen: parseApiValue(onOpen, OnOpen.values, (it) => it.apiValue),
        keyboard: parseApiValue(
          keyboard,
          TemplateKeyboard.values,
          (it) => it.apiValue,
        ),
        audio: audio,
        quality: parseApiValue(
          quality,
          TemplateQuality.values,
          (it) => it.apiValue,
        ),
      ),
    );
  }
  throw const FormatException('invalid template');
}

Map<String, Object?> templateJson(TemplateDraft draft) {
  final settings = draft.settings;
  return {
    'name': draft.name,
    'starting_size': settings.startingSize.apiValue,
    'on_close': settings.onClose.apiValue,
    'on_open': settings.onOpen.apiValue,
    'keyboard': settings.keyboard.apiValue,
    'audio': settings.audio,
    'quality': settings.quality.apiValue,
  };
}
