import 'package:descpy_app/features/apps/domain/app_template.dart';
import 'package:descpy_app/features/apps/domain/template_draft.dart';
import 'package:descpy_app/features/apps/domain/template_list.dart';
import 'package:flutter_test/flutter_test.dart';

const chat = AppTemplate(
  id: 1,
  name: 'Work chat',
  settings: TemplateSettings(),
);
const browser = AppTemplate(
  id: 2,
  name: 'Big browser',
  settings: TemplateSettings(startingSize: StartingSize.quadHd),
);

void main() {
  group('TemplateList', () {
    const list = TemplateList(
      templates: [AppTemplate.builtIn, chat, browser],
      selectedId: 2,
    );

    test('knows the picked template', () {
      expect(list.selected, browser);
    });

    test('falls back to Default for a template that is gone', () {
      expect(list.withSelected(7).selected, AppTemplate.builtIn);
      expect(list.without(2).selected, AppTemplate.builtIn);
      expect(list.without(2).selectedId, AppTemplate.builtIn.id);
      expect(list.without(2).templates, const [AppTemplate.builtIn, chat]);
    });

    test('keeps the picked template when another one is deleted', () {
      expect(list.without(1).selected, browser);
    });

    test('replaces a template in its place, and adds a new one at the end', () {
      const renamed = AppTemplate(
        id: 1,
        name: 'Chat',
        settings: TemplateSettings(),
      );
      const added = AppTemplate(
        id: 3,
        name: 'Video',
        settings: TemplateSettings(),
      );
      expect(list.withSaved(renamed).templates, const [
        AppTemplate.builtIn,
        renamed,
        browser,
      ]);
      expect(list.withSaved(added).templates.last, added);
      expect(list.withSaved(added).selectedId, 2);
    });

    test('has only Default before it is loaded', () {
      expect(const TemplateList().templates, const [AppTemplate.builtIn]);
      expect(const TemplateList().selected.isBuiltIn, isTrue);
    });
  });

  group('the name of a draft', () {
    TemplateNameError? errorOf(String name) =>
        TemplateDraft(name: name).nameError;

    test('needs a character that is not a space', () {
      expect(errorOf(''), TemplateNameError.missing);
      expect(errorOf('   '), TemplateNameError.missing);
      expect(errorOf(' a '), isNull);
    });

    test('has at most 40 characters, however they are encoded', () {
      expect(errorOf('a' * 40), isNull);
      expect(errorOf('  ${'a' * 40}  '), isNull);
      expect(errorOf('a' * 41), TemplateNameError.tooLong);
      expect(errorOf('📞' * 40), isNull);
      expect(errorOf('📞' * 41), TemplateNameError.tooLong);
    });

    test('has no control characters', () {
      expect(errorOf('a\tb'), TemplateNameError.notAllowed);
      expect(errorOf('a\u2028b'), TemplateNameError.notAllowed);
      // Emoji are joined with a format character.
      expect(errorOf('👨‍👩‍👧'), isNull);
    });
  });
}
