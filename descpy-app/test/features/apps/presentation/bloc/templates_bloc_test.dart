import 'dart:async';

import 'package:descpy_app/core/domain/health_report.dart';
import 'package:descpy_app/core/domain/sidecar_exception.dart';
import 'package:descpy_app/core/domain/sidecar_state.dart';
import 'package:descpy_app/core/presentation/load_status.dart';
import 'package:descpy_app/features/apps/domain/app_template.dart';
import 'package:descpy_app/features/apps/domain/template_draft.dart';
import 'package:descpy_app/features/apps/domain/template_list.dart';
import 'package:descpy_app/features/apps/presentation/bloc/templates_bloc.dart';
import 'package:fake_async/fake_async.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../../../support/fake_sidecar_api.dart';
import '../../../../support/monitors.dart';
import '../../../../support/reported_errors.dart';

const chat = AppTemplate(
  id: 1,
  name: 'Work chat',
  settings: TemplateSettings(audio: false),
);
const browser = AppTemplate(
  id: 2,
  name: 'Big browser',
  settings: TemplateSettings(startingSize: StartingSize.quadHd),
);
const stored = TemplateList(templates: [AppTemplate.builtIn, chat, browser]);
const failure = SidecarResponseException('storage unavailable');

/// The templates of the open Apps screen without its widgets, in fake time.
class _Templates {
  _Templates(this.api, this.async) : monitors = Monitors(api) {
    bloc = TemplatesBloc(repository: api, health: monitors.health);
    send(const TemplatesOpened());
  }

  final FakeSidecarApi api;
  final FakeAsync async;
  final Monitors monitors;
  late final TemplatesBloc bloc;

  TemplatesState get state => bloc.state;
  TemplateEditor? get editor => state.editor;

  void settle() => async.elapse(const Duration(milliseconds: 10));

  void send(TemplatesEvent event) {
    bloc.add(event);
    settle();
  }

  void edit(AppTemplate? template, {String? name}) {
    send(TemplateEditorOpened(template));
    if (name != null) send(TemplateNameChanged(name));
  }

  void close() {
    unawaited(bloc.close());
    unawaited(monitors.close());
    async.elapse(const Duration(minutes: 1));
  }
}

void main() {
  void withTemplates(
    void Function(_Templates it) body, {
    FakeSidecarApi? api,
  }) => fakeAsync((async) {
    final it = _Templates(api ?? FakeSidecarApi(templates: stored), async);
    body(it);
    it.close();
  });

  group('loading', () {
    test('happens when Apps is opened, and each time after that', () {
      withTemplates((it) {
        expect(it.state.loaded, stored);
        expect(it.state.status, LoadStatus.loaded);
        expect(it.api.templatesCalls, 1);

        it.send(const TemplatesClosed());
        expect(it.state.loaded, stored);
        it.send(const TemplatesOpened());
        expect(it.api.templatesCalls, 2);
      });
    });

    test(
      'waits until descpy is healthy, and happens again after a restart',
      () {
        final api = FakeSidecarApi(templates: stored)
          ..health = const Unhealthy(reason: 'Broken.', hint: 'Repair it.');
        withTemplates(api: api, (it) {
          expect(api.templatesCalls, 0);
          expect(it.state.list, const TemplateList());

          api.health = const Healthy();
          it.monitors.health.check();
          it.settle();
          expect(api.templatesCalls, 1);

          it.monitors.sidecar.become(const SidecarRestarting());
          it.settle();
          it.monitors.sidecar.become(const SidecarRunning());
          it.settle();
          expect(api.templatesCalls, 2);

          it.send(const TemplatesClosed());
          it.monitors.sidecar.become(const SidecarRestarting());
          it.settle();
          it.monitors.sidecar.become(const SidecarRunning());
          it.settle();
          expect(api.templatesCalls, 2);
        });
      },
    );

    test('that fails leaves Default, checks health, and can be repeated', () {
      final api = FakeSidecarApi(templates: stored, templatesError: failure);
      withTemplates(api: api, (it) {
        expect(it.state.status, LoadStatus.failed);
        expect(it.state.loaded, isNull);
        expect(it.state.list.selected, AppTemplate.builtIn);
        expect(api.healthCalls, 2);

        api.templatesError = null;
        it.send(const TemplatesRefreshRequested());
        expect(it.state.loaded, stored);
      });
    });

    test('reports an unexpected error', () {
      final errors = reportedErrors();
      final api = FakeSidecarApi(templatesError: Exception('bug'));
      withTemplates(api: api, (it) {
        expect(it.state.status, LoadStatus.failed);
        expect(errors, [api.templatesError]);
      });
    });

    test('ignores an answer that is older than a change', () {
      withTemplates((it) {
        final gate = it.api.templatesGate = Completer();
        it.send(const TemplatesRefreshRequested());
        it.send(const TemplatePicked(browser));
        it.edit(null, name: 'Video');
        it.send(const TemplateSaveRequested());
        gate.complete();
        it.settle();
        expect(it.state.status, LoadStatus.loaded);
        expect(it.state.list, it.api.templates);
        expect(it.state.list.selected.name, 'Video');
      });
    });
  });

  group('picking', () {
    test('applies at once and is saved', () {
      withTemplates((it) {
        it.api.templateSelectGate = Completer();
        it.send(const TemplatePicked(browser));
        expect(it.state.list.selected, browser);
        it.api.templateSelectGate!.complete();
        it.settle();
        expect(it.api.templates.selected, browser);
        expect(it.state.isPickUnsaved, isFalse);
      });
    });

    test('twice quickly saves the last one last', () {
      withTemplates((it) {
        final gate = it.api.templateSelectGate = Completer();
        it
          ..send(const TemplatePicked(browser))
          ..send(const TemplatePicked(chat));
        // The second waits for the first, which could otherwise overtake it.
        expect(it.api.templateSelects, [2]);
        gate.complete();
        it.settle();
        expect(it.api.templateSelects, [2, 1]);
        expect(it.state.list.selected, chat);
      });
    });

    test('that is not saved stays, also after loading again', () {
      withTemplates((it) {
        it.api.templateSelectError = failure;
        it.send(const TemplatePicked(browser));
        expect(it.state.list.selected, browser);
        expect(it.state.isPickUnsaved, isTrue);
        expect(it.api.healthCalls, 2);

        it.send(const TemplatesRefreshRequested());
        expect(it.state.list.selected, browser);

        it.api.templateSelectError = null;
        it.send(const TemplatePicked(chat));
        expect(it.state.isPickUnsaved, isFalse);
        expect(it.api.templates.selected, chat);
      });
    });

    test('gives way to Default when the template is gone', () {
      withTemplates((it) {
        it.api.templateSelectError = failure;
        it.send(const TemplatePicked(browser));
        it.api.templates = stored.without(browser.id);
        it.send(const TemplatesRefreshRequested());
        expect(it.state.list.selected, AppTemplate.builtIn);
      });
    });
  });

  group('the editor', () {
    test('starts with the values of Default, or of the template', () {
      withTemplates((it) {
        it.edit(null);
        expect(it.editor, const TemplateEditor());
        it.edit(chat);
        expect(
          it.editor,
          TemplateEditor(
            original: chat,
            draft: TemplateDraft(name: chat.name, settings: chat.settings),
          ),
        );
        it.send(const TemplateEditorClosed());
        expect(it.editor, isNull);
        expect(it.api.templateSaves, isEmpty);
      });
    });

    test('does not open for Default', () {
      withTemplates((it) {
        it.edit(AppTemplate.builtIn);
        expect(it.editor, isNull);
      });
    });

    test('keeps the input while the service restarts and Apps is closed', () {
      withTemplates((it) {
        it.edit(null, name: 'Video');
        it
          ..send(const TemplatesClosed())
          ..monitors.sidecar.become(const SidecarRestarting())
          ..settle()
          ..monitors.sidecar.become(const SidecarRunning())
          ..send(const TemplatesOpened());
        expect(it.editor?.draft.name, 'Video');
      });
    });
  });

  group('saving', () {
    const settings = TemplateSettings(quality: TemplateQuality.low);

    test('a new template closes the editor and picks it', () {
      withTemplates((it) {
        it.edit(null, name: ' Video ');
        it.send(const TemplateSettingsChanged(settings));
        it.send(const TemplateSaveRequested());
        expect(it.api.templateSaves, [
          (
            id: null,
            draft: const TemplateDraft(name: ' Video ', settings: settings),
          ),
        ]);
        expect(it.editor, isNull);
        expect(
          it.state.list.selected,
          const AppTemplate(id: 3, name: 'Video', settings: settings),
        );
        expect(it.api.templates.selectedId, 3);
      });
    });

    test('an edited template leaves the picked one', () {
      withTemplates((it) {
        it.edit(chat, name: 'Chat');
        it.send(const TemplateSaveRequested());
        expect(it.api.templateSaves.single.id, chat.id);
        expect(it.editor, isNull);
        expect(it.state.list.templates[1].name, 'Chat');
        expect(it.state.list.selected, AppTemplate.builtIn);
        expect(it.api.templateSelects, isEmpty);
      });
    });

    test('three times quickly creates one template', () {
      withTemplates((it) {
        it.edit(null, name: 'Video');
        final gate = it.api.templateSaveGate = Completer();
        for (var i = 0; i < 3; i++) {
          it.send(const TemplateSaveRequested());
        }
        expect(it.editor?.status, TemplateEditorStatus.saving);
        gate.complete();
        it.settle();
        expect(it.api.templateSaves, hasLength(1));
      });
    });

    test('without a name sends nothing, and counts every attempt', () {
      withTemplates((it) {
        it.edit(null);
        it.send(const TemplateSaveRequested());
        expect(it.editor?.nameError, TemplateNameError.missing);
        final rejections = it.editor!.rejections;
        it.send(const TemplateSaveRequested());
        expect(it.editor!.rejections, greaterThan(rejections));
        expect(it.api.templateSaves, isEmpty);

        it.send(const TemplateNameChanged('V'));
        expect(it.editor?.nameError, isNull);
      });
    });

    test('with a taken name keeps the input, and checks no health', () {
      withTemplates((it) {
        it.edit(null, name: 'work CHAT');
        it.send(const TemplateSettingsChanged(settings));
        it.send(const TemplateSaveRequested());
        expect(it.editor?.nameError, TemplateNameError.taken);
        expect(it.editor?.status, TemplateEditorStatus.editing);
        expect(
          it.editor?.draft,
          const TemplateDraft(name: 'work CHAT', settings: settings),
        );
        expect(it.api.healthCalls, 1);
      });
    });

    test('that fails keeps the input, loads again, and can be repeated', () {
      withTemplates((it) {
        it.api.templateSaveError = failure;
        it.edit(null, name: 'Video');
        it.send(const TemplateSaveRequested());
        expect(it.editor?.status, TemplateEditorStatus.saveFailed);
        expect(it.editor?.draft.name, 'Video');
        expect(it.api.healthCalls, 2);
        expect(it.api.templatesCalls, 2);

        it.api.templateSaveError = null;
        it.send(const TemplateSaveRequested());
        expect(it.editor, isNull);
      });
    });

    test('that ends after leaving neither picks it nor touches the next', () {
      withTemplates((it) {
        it.edit(null, name: 'Video');
        final gate = it.api.templateSaveGate = Completer();
        it.send(const TemplateSaveRequested());
        it.send(const TemplateEditorClosed());
        it.edit(chat);
        gate.complete();
        it.settle();
        expect(it.state.list.templates.last.name, 'Video');
        expect(it.state.list.selected, AppTemplate.builtIn);
        expect(it.editor?.original, chat);
        expect(it.editor?.status, TemplateEditorStatus.editing);
      });
    });

    test('reports an unexpected error', () {
      final errors = reportedErrors();
      withTemplates((it) {
        it.api.templateSaveError = Exception('bug');
        it.edit(null, name: 'Video');
        it.send(const TemplateSaveRequested());
        expect(it.editor?.status, TemplateEditorStatus.saveFailed);
        expect(errors, [it.api.templateSaveError]);
      });
    });
  });

  group('deleting', () {
    test('the picked template picks Default', () {
      withTemplates((it) {
        it.send(const TemplatePicked(chat));
        it.edit(chat);
        it.send(const TemplateDeleteRequested());
        expect(it.api.templateDeletes, [chat.id]);
        expect(it.editor, isNull);
        expect(it.state.list.templates, const [AppTemplate.builtIn, browser]);
        expect(it.state.list.selected, AppTemplate.builtIn);
      });
    });

    test('that fails keeps the editor', () {
      withTemplates((it) {
        it.api.templateDeleteError = failure;
        it.edit(chat, name: 'Chat');
        it.send(const TemplateDeleteRequested());
        expect(it.editor?.status, TemplateEditorStatus.deleteFailed);
        expect(it.editor?.draft.name, 'Chat');
        expect(it.state.list.templates, stored.templates);
      });
    });

    test('is impossible for a new template', () {
      withTemplates((it) {
        it.edit(null, name: 'Video');
        it.send(const TemplateDeleteRequested());
        expect(it.api.templateDeletes, isEmpty);
        expect(it.editor?.status, TemplateEditorStatus.editing);
      });
    });
  });
}
