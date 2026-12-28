import 'package:descpy_app/features/apps/domain/app_template.dart';
import 'package:equatable/equatable.dart';

/// All templates, Default first, and which of them the user picked.
class TemplateList extends Equatable {
  const TemplateList({
    this.templates = const [AppTemplate.builtIn],
    this.selectedId = 0,
  });

  final List<AppTemplate> templates;
  final int selectedId;

  /// The picked template, or Default if that one is gone.
  AppTemplate get selected => templates.firstWhere(
    (template) => template.id == selectedId,
    orElse: () => AppTemplate.builtIn,
  );

  TemplateList withSelected(int id) =>
      TemplateList(templates: templates, selectedId: id);

  /// With [saved] in place of the template with its id, or else at the end.
  TemplateList withSaved(AppTemplate saved) {
    final isKnown = templates.any((template) => template.id == saved.id);
    return TemplateList(
      templates: [
        for (final template in templates)
          template.id == saved.id ? saved : template,
        if (!isKnown) saved,
      ],
      selectedId: selectedId,
    );
  }

  /// Without the template with this [id]. Picks Default if it was picked.
  TemplateList without(int id) => TemplateList(
    templates: [
      for (final template in templates)
        if (template.id != id) template,
    ],
    selectedId: selectedId == id ? AppTemplate.builtIn.id : selectedId,
  );

  @override
  List<Object?> get props => [templates, selectedId];
}
