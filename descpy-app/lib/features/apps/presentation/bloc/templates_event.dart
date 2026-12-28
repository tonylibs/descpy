part of 'templates_bloc.dart';

sealed class TemplatesEvent {
  const TemplatesEvent();
}

/// The user sees Apps from now on.
class TemplatesOpened extends TemplatesEvent {
  const TemplatesOpened();
}

/// The user left Apps. What was loaded and an open editor stay.
class TemplatesClosed extends TemplatesEvent {
  const TemplatesClosed();
}

/// Loads the templates, if that is possible.
class TemplatesRefreshRequested extends TemplatesEvent {
  const TemplatesRefreshRequested();
}

/// The user wants apps to open with [template] from now on.
class TemplatePicked extends TemplatesEvent {
  const TemplatePicked(this.template);

  final AppTemplate template;
}

/// Starts to edit [template], or a new one if it is null.
class TemplateEditorOpened extends TemplatesEvent {
  const TemplateEditorOpened([this.template]);

  final AppTemplate? template;
}

/// Leaves the editor without saving.
class TemplateEditorClosed extends TemplatesEvent {
  const TemplateEditorClosed();
}

class TemplateNameChanged extends TemplatesEvent {
  const TemplateNameChanged(this.name);

  final String name;
}

class TemplateSettingsChanged extends TemplatesEvent {
  const TemplateSettingsChanged(this.settings);

  final TemplateSettings settings;
}

/// Saves what is in the editor and closes it.
class TemplateSaveRequested extends TemplatesEvent {
  const TemplateSaveRequested();
}

/// Deletes the template that is in the editor and closes it.
class TemplateDeleteRequested extends TemplatesEvent {
  const TemplateDeleteRequested();
}
