part of 'templates_bloc.dart';

class TemplatesState extends Equatable {
  const TemplatesState({
    this.loaded,
    this.status = LoadStatus.none,
    this.isPickUnsaved = false,
    this.editor,
  });

  /// The last list, kept while the app runs. Null until it was loaded once.
  final TemplateList? loaded;

  /// How loading the list goes.
  final LoadStatus status;

  /// Whether the last pick couldn't be saved, so that it only applies until the
  /// app is closed.
  final bool isPickUnsaved;

  /// Null while no template is being edited.
  final TemplateEditor? editor;

  /// Only Default as long as nothing was loaded.
  TemplateList get list => loaded ?? const TemplateList();

  TemplatesState copyWith({
    TemplateList? loaded,
    LoadStatus? status,
    bool? isPickUnsaved,
    TemplateEditor? Function()? editor,
  }) => TemplatesState(
    loaded: loaded ?? this.loaded,
    status: status ?? this.status,
    isPickUnsaved: isPickUnsaved ?? this.isPickUnsaved,
    editor: editor == null ? this.editor : editor(),
  );

  @override
  List<Object?> get props => [loaded, status, isPickUnsaved, editor];
}

enum TemplateEditorStatus {
  editing,
  saving,
  saveFailed,
  deleting,
  deleteFailed,
}

/// A template that the user is editing.
class TemplateEditor extends Equatable {
  const TemplateEditor({
    this.original,
    this.draft = const TemplateDraft(),
    this.status = TemplateEditorStatus.editing,
    this.nameError,
    this.rejections = 0,
  });

  /// The template as it was saved last. Null for a new one.
  final AppTemplate? original;

  final TemplateDraft draft;
  final TemplateEditorStatus status;

  /// Why the template couldn't be saved with its name. Null once that changed.
  final TemplateNameError? nameError;

  /// How often the name was rejected. Changes also if the reason is the same.
  final int rejections;

  bool get isBusy =>
      status == TemplateEditorStatus.saving ||
      status == TemplateEditorStatus.deleting;

  TemplateEditor copyWith({
    TemplateDraft? draft,
    TemplateEditorStatus? status,
    TemplateNameError? Function()? nameError,
    int? rejections,
  }) => TemplateEditor(
    original: original,
    draft: draft ?? this.draft,
    status: status ?? this.status,
    nameError: nameError == null ? this.nameError : nameError(),
    rejections: rejections ?? this.rejections,
  );

  @override
  List<Object?> get props => [original, draft, status, nameError, rejections];
}
