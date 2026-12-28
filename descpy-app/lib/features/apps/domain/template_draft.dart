import 'package:descpy_app/features/apps/domain/app_template.dart';
import 'package:equatable/equatable.dart';

/// The most characters of a template's name, without spaces around it.
const maxTemplateNameLength = 40;

/// Why a template can't be saved with its name.
enum TemplateNameError { missing, tooLong, notAllowed, taken }

/// A template as the user is editing it.
class TemplateDraft extends Equatable {
  const TemplateDraft({
    this.name = '',
    this.settings = const TemplateSettings(),
  });

  // The control characters and line breaks that the sidecar refuses.
  static final _notAllowed = RegExp(r'[\p{Cc}\p{Zl}\p{Zp}]', unicode: true);

  final String name;
  final TemplateSettings settings;

  /// What is wrong with [name], as far as that is known without the sidecar.
  TemplateNameError? get nameError {
    final trimmed = name.trim();
    if (trimmed.isEmpty) return TemplateNameError.missing;
    // Counted like the sidecar does it, not in UTF-16 units.
    if (trimmed.runes.length > maxTemplateNameLength) {
      return TemplateNameError.tooLong;
    }
    if (_notAllowed.hasMatch(trimmed)) return TemplateNameError.notAllowed;
    return null;
  }

  TemplateDraft copyWith({String? name, TemplateSettings? settings}) =>
      TemplateDraft(
        name: name ?? this.name,
        settings: settings ?? this.settings,
      );

  @override
  List<Object?> get props => [name, settings];
}
