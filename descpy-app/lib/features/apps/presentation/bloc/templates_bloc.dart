import 'package:bloc_concurrency/bloc_concurrency.dart';
import 'package:descpy_app/core/application/health_monitor.dart';
import 'package:descpy_app/core/domain/sidecar_exception.dart';
import 'package:descpy_app/core/presentation/load_status.dart';
import 'package:descpy_app/features/apps/domain/app_template.dart';
import 'package:descpy_app/features/apps/domain/template_draft.dart';
import 'package:descpy_app/features/apps/domain/template_list.dart';
import 'package:descpy_app/features/apps/domain/templates_repository.dart';
import 'package:equatable/equatable.dart';
import 'package:flutter_bloc/flutter_bloc.dart';

part 'templates_event.dart';
part 'templates_state.dart';

/// The templates for opening apps: which there are, which one is picked, and the
/// one that is being edited.
class TemplatesBloc extends Bloc<TemplatesEvent, TemplatesState> {
  TemplatesBloc({required this._repository, required this._health})
    : super(const TemplatesState()) {
    on<TemplatesOpened>(_onOpened);
    on<TemplatesClosed>((_, _) {
      _isOpen = false;
      _loadWhenReady();
    });
    // A newer request ends the older one, whose result is then ignored.
    on<TemplatesRefreshRequested>(
      _onRefreshRequested,
      transformer: restartable(),
    );
    on<TemplatePicked>((event, emit) => _pick(event.template.id, emit));
    on<TemplateEditorOpened>(_onEditorOpened);
    on<TemplateEditorClosed>((_, emit) => _closeEditor(emit));
    on<TemplateNameChanged>(_onNameChanged);
    on<TemplateSettingsChanged>(_onSettingsChanged);
    on<TemplateSaveRequested>(_onSaveRequested);
    on<TemplateDeleteRequested>(_onDeleteRequested);
  }

  final TemplatesRepository _repository;
  final HealthMonitor _health;

  var _isOpen = false;

  /// Whether health is followed, which goes on while Apps is closed.
  var _isFollowing = false;

  /// Whether the user sees Apps and the service can be used.
  var _isReady = false;

  /// Changes with everything that is changed here, so that a load notices that
  /// its answer may be older.
  var _changes = 0;

  /// Changes whenever an editor opens or closes, so that saving and deleting
  /// notice that theirs is gone.
  var _editors = 0;

  /// The picked template as long as the sidecar doesn't know about it.
  int? _unsavedPick;
  var _isSavingPick = false;

  Future<void> _onOpened(
    TemplatesOpened event,
    Emitter<TemplatesState> emit,
  ) async {
    _isOpen = true;
    _loadWhenReady();
    if (_isFollowing) return;
    _isFollowing = true;
    await emit.onEach(_health.states, onData: (_) => _loadWhenReady());
  }

  void _loadWhenReady() {
    final wasReady = _isReady;
    _isReady = _isOpen && _health.state.canMirror;
    if (_isReady && !wasReady) add(const TemplatesRefreshRequested());
  }

  Future<void> _onRefreshRequested(
    TemplatesRefreshRequested event,
    Emitter<TemplatesState> emit,
  ) async {
    emit(state.copyWith(status: LoadStatus.loading));
    try {
      TemplateList list;
      int changes;
      do {
        changes = _changes;
        list = await _repository.fetchTemplates();
        if (emit.isDone) return;
      } while (changes != _changes);
      emit(state.copyWith(loaded: _withPick(list), status: LoadStatus.loaded));
    } on Object catch (error, stackTrace) {
      if (emit.isDone) return;
      emit(state.copyWith(status: LoadStatus.failed));
      _report(error, stackTrace);
    }
  }

  /// Keeps a pick that couldn't be saved, unless its template is gone.
  TemplateList _withPick(TemplateList list) {
    final pick = _unsavedPick;
    final isKnown = list.templates.any((template) => template.id == pick);
    return pick != null && isKnown ? list.withSelected(pick) : list;
  }

  Future<void> _pick(int id, Emitter<TemplatesState> emit) async {
    _changes++;
    _unsavedPick = id;
    emit(
      state.copyWith(loaded: state.list.withSelected(id), isPickUnsaved: false),
    );
    // One after the other, so that the last pick is also the last one saved.
    if (_isSavingPick) return;
    _isSavingPick = true;
    await _savePick(emit);
    _isSavingPick = false;
  }

  Future<void> _savePick(Emitter<TemplatesState> emit) async {
    while (_unsavedPick != null) {
      final id = _unsavedPick!;
      var hasFailed = false;
      try {
        await _repository.selectTemplate(id);
        _changes++;
      } on Object catch (error, stackTrace) {
        if (emit.isDone) return;
        hasFailed = true;
        _report(error, stackTrace);
      }
      if (_unsavedPick != id) continue;
      if (!hasFailed) {
        _unsavedPick = null;
      } else {
        if (!emit.isDone) emit(state.copyWith(isPickUnsaved: true));
        return;
      }
    }
  }

  void _onEditorOpened(
    TemplateEditorOpened event,
    Emitter<TemplatesState> emit,
  ) {
    final template = event.template;
    if (template != null && template.isBuiltIn) return;
    _editors++;
    final editor = TemplateEditor(
      original: template,
      draft: template == null
          ? const TemplateDraft()
          : TemplateDraft(name: template.name, settings: template.settings),
    );
    emit(state.copyWith(editor: () => editor));
  }

  void _closeEditor(Emitter<TemplatesState> emit) {
    _editors++;
    emit(state.copyWith(editor: () => null));
  }

  void _onNameChanged(TemplateNameChanged event, Emitter<TemplatesState> emit) {
    final editor = state.editor;
    if (editor == null || event.name == editor.draft.name) return;
    final next = editor.copyWith(
      draft: editor.draft.copyWith(name: event.name),
      nameError: () => null,
    );
    emit(state.copyWith(editor: () => next));
  }

  void _onSettingsChanged(
    TemplateSettingsChanged event,
    Emitter<TemplatesState> emit,
  ) {
    final editor = state.editor;
    if (editor == null) return;
    final next = editor.copyWith(
      draft: editor.draft.copyWith(settings: event.settings),
    );
    emit(state.copyWith(editor: () => next));
  }

  Future<void> _onSaveRequested(
    TemplateSaveRequested event,
    Emitter<TemplatesState> emit,
  ) async {
    final editor = state.editor;
    if (editor == null || editor.isBusy) return;
    final draft = editor.draft;
    if (draft.nameError case final error?) return _rejectName(error, emit);

    final editors = _editors;
    bool isGone() => emit.isDone || editors != _editors;
    _setStatus(TemplateEditorStatus.saving, emit);
    try {
      final result = await _repository.saveTemplate(
        draft,
        id: editor.original?.id,
      );
      switch (result) {
        case TemplateSaved(:final template):
          _changes++;
          if (emit.isDone) return;
          // Also if the editor is gone: the template is there anyway.
          emit(state.copyWith(loaded: state.list.withSaved(template)));
          if (isGone()) return;
          _closeEditor(emit);
          if (editor.original == null) await _pick(template.id, emit);
        case TemplateNameTaken():
          if (isGone()) return;
          // The name may have been changed meanwhile.
          if (state.editor!.draft.name == draft.name) {
            _rejectName(TemplateNameError.taken, emit);
          } else {
            _setStatus(TemplateEditorStatus.saveFailed, emit);
          }
      }
    } on Object catch (error, stackTrace) {
      if (!isGone()) _setStatus(TemplateEditorStatus.saveFailed, emit);
      if (!emit.isDone) _reloadAfter(error, stackTrace);
    }
  }

  void _rejectName(TemplateNameError error, Emitter<TemplatesState> emit) {
    final editor = state.editor!;
    final next = editor.copyWith(
      status: TemplateEditorStatus.editing,
      nameError: () => error,
      rejections: editor.rejections + 1,
    );
    emit(state.copyWith(editor: () => next));
  }

  Future<void> _onDeleteRequested(
    TemplateDeleteRequested event,
    Emitter<TemplatesState> emit,
  ) async {
    final editor = state.editor;
    final id = editor?.original?.id;
    if (editor == null || editor.isBusy || id == null) return;

    final editors = _editors;
    bool isGone() => emit.isDone || editors != _editors;
    _setStatus(TemplateEditorStatus.deleting, emit);
    try {
      await _repository.deleteTemplate(id);
      _changes++;
      if (_unsavedPick == id) _unsavedPick = null;
      if (emit.isDone) return;
      emit(state.copyWith(loaded: state.list.without(id)));
      if (!isGone()) _closeEditor(emit);
    } on Object catch (error, stackTrace) {
      if (!isGone()) _setStatus(TemplateEditorStatus.deleteFailed, emit);
      if (!emit.isDone) _reloadAfter(error, stackTrace);
    }
  }

  void _setStatus(TemplateEditorStatus status, Emitter<TemplatesState> emit) {
    final next = state.editor!.copyWith(status: status);
    emit(state.copyWith(editor: () => next));
  }

  /// The change may have been made although its answer got lost.
  void _reloadAfter(Object error, StackTrace stackTrace) {
    _report(error, stackTrace);
    add(const TemplatesRefreshRequested());
  }

  void _report(Object error, StackTrace stackTrace) {
    if (error is SidecarException) {
      // The service may have stopped, or a component may have broken.
      _health.check();
    } else {
      addError(error, stackTrace);
    }
  }
}
