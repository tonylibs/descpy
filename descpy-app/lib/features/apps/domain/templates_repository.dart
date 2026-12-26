import 'package:descpy_app/features/apps/domain/app_template.dart';
import 'package:descpy_app/features/apps/domain/template_draft.dart';
import 'package:descpy_app/features/apps/domain/template_list.dart';
import 'package:equatable/equatable.dart';

/// The sidecar's templates for opening apps. Failures throw a `SidecarException`.
abstract interface class TemplatesRepository {
  Future<TemplateList> fetchTemplates();

  /// Replaces the template with this [id], or creates one if it is null.
  Future<TemplateSaveResult> saveTemplate(TemplateDraft draft, {int? id});

  /// Also completes if there is no such template any more.
  Future<void> deleteTemplate(int id);

  /// Remembers the template that the user picked.
  Future<void> selectTemplate(int id);
}

/// What came of saving a template.
sealed class TemplateSaveResult extends Equatable {
  const TemplateSaveResult();
}

class TemplateSaved extends TemplateSaveResult {
  const TemplateSaved(this.template);

  final AppTemplate template;

  @override
  List<Object?> get props => [template];
}

/// Nothing was saved, because another template has this name.
class TemplateNameTaken extends TemplateSaveResult {
  const TemplateNameTaken();

  @override
  List<Object?> get props => const [];
}
