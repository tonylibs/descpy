import 'dart:async';

import 'package:descpy_app/core/domain/sidecar_exception.dart';
import 'package:descpy_app/core/domain/sidecar_state.dart';
import 'package:descpy_app/core/ui/app_dropdown.dart';
import 'package:descpy_app/core/ui/app_popup.dart';
import 'package:descpy_app/core/ui/app_switch.dart';
import 'package:descpy_app/features/apps/domain/app_template.dart';
import 'package:descpy_app/features/apps/domain/template_draft.dart';
import 'package:descpy_app/features/apps/domain/template_list.dart';
import 'package:descpy_app/features/apps/presentation/template_picker.dart';
import 'package:flutter/gestures.dart';
import 'package:flutter/services.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart' show Material;
import 'package:naked_ui/naked_ui.dart' show NakedDialog;

import '../../../support/apps_page.dart';
import '../../../support/fake_app_sidecar.dart';
import '../../../support/fake_sidecar_api.dart';
import '../../../support/pump_app.dart';

const chat = AppTemplate(
  id: 1,
  name: 'Work chat',
  settings: TemplateSettings(onOpen: OnOpen.restart),
);
const browser = AppTemplate(
  id: 2,
  name: 'Big browser',
  settings: TemplateSettings(
    startingSize: StartingSize.quadHd,
    audio: false,
    quality: TemplateQuality.low,
  ),
);
const templates = [AppTemplate.builtIn, chat, browser];
const failure = SidecarResponseException('storage unavailable');
const loadFailed = "Couldn't load your templates. Apps open with Default.";
const saveFailed = "Couldn't save the template. Try again.";
const defaultSummary = 'Phone size · Audio on · Best quality';
const browserSummary = '1440p size · Audio off · Low bandwidth';

FakeSidecarApi apiWithTemplates({int selectedId = 0}) =>
    apiWith()
      ..templates = TemplateList(templates: templates, selectedId: selectedId);

final picker = find.descendant(
  of: find.byType(TemplatePicker),
  matching: find.byType(AppDropdown),
);
final nameField = find.byType(EditableText).last;
final panel = find.byType(NakedDialog);

Finder choice(String name) => find.widgetWithText(PopupChoice, name);

String pickedName(WidgetTester tester) =>
    tester.widget<AppDropdown>(picker).value;

Future<void> openPicker(WidgetTester tester) async {
  await scrollTo(tester, find.byType(TemplatePicker));
  await scrollAndTap(tester, picker);
}

Future<void> pick(WidgetTester tester, String name) async {
  await openPicker(tester);
  await scrollAndTap(tester, choice(name));
}

Future<void> newTemplate(WidgetTester tester) async {
  await openPicker(tester);
  await scrollAndTap(tester, find.text('New template'));
}

Future<void> edit(WidgetTester tester, String name) async {
  await openPicker(tester);
  await scrollAndTap(tester, find.byTooltip('Edit $name'));
}

Future<void> press(WidgetTester tester, LogicalKeyboardKey key) async {
  await tester.sendKeyEvent(key);
  await tester.pumpAndSettle();
}

Future<void> rightClick(WidgetTester tester, String app) async {
  await scrollTo(tester, tileOf(app));
  await tester.tap(
    tileOf(app),
    buttons: kSecondaryButton,
    kind: PointerDeviceKind.mouse,
  );
  await tester.pumpAndSettle();
}

bool isNameFocused(WidgetTester tester) =>
    tester.widget<EditableText>(nameField).focusNode.hasFocus;

String enteredName(WidgetTester tester) =>
    tester.widget<EditableText>(nameField).controller.text;

bool isPickerFocused(WidgetTester tester) =>
    tester
        .getSemantics(find.bySemanticsLabel('Open with'))
        .getSemanticsData()
        .flagsCollection
        .isFocused
        .toBoolOrNull() ??
    false;

void main() {
  group('the picker', () {
    testWidgets('shows the picked template and what it does', (tester) async {
      await openApps(tester, apiWithTemplates());
      expect(pickedName(tester), 'Default');
      expect(find.text(defaultSummary), findsOneWidget);

      await openPicker(tester);
      expect(
        [
          for (final choice in tester.widgetList<PopupChoice>(
            find.byType(PopupChoice),
          ))
            (choice.label, choice.isSelected),
        ],
        [('Default', true), ('Work chat', false), ('Big browser', false)],
      );
      expect(find.byTooltip('Edit Default'), findsNothing);
      expect(find.byTooltip('Edit Work chat'), findsOneWidget);
      expect(find.text('New template'), findsOneWidget);
    });

    testWidgets('picks a template for the next apps, and remembers it', (
      tester,
    ) async {
      final api = apiWithTemplates();
      await openApps(tester, api);
      await pick(tester, 'Big browser');

      expect(pickedName(tester), 'Big browser');
      expectAnnounced(tester, browserSummary);
      expect(api.templateSelects, [browser.id]);
      await scrollAndTap(tester, tileOf('Zalo'));
      expect(api.appRuns.single.templateId, browser.id);
      expect(api.appRuns.single.package, zalo.package);
    });

    testWidgets('starts with what was picked before', (tester) async {
      await openApps(tester, apiWithTemplates(selectedId: browser.id));
      expect(pickedName(tester), 'Big browser');
      expect(find.text(browserSummary), findsOneWidget);
    });

    testWidgets('keeps a choice that cannot be saved, and says so', (
      tester,
    ) async {
      final api = apiWithTemplates()..templateSelectError = failure;
      await openApps(tester, api);
      await pick(tester, 'Big browser');
      const text =
          "Couldn't save this choice. It applies until descpy is closed.";
      expect(pickedName(tester), 'Big browser');
      expectAnnounced(tester, text);

      api.templateSelectError = null;
      await pick(tester, 'Big browser');
      expect(find.text(text), findsNothing);
    });

    testWidgets('offers Retry when nothing could be loaded', (tester) async {
      final api = apiWithTemplates()..templatesError = failure;
      await openApps(tester, api);
      expectAnnounced(tester, loadFailed);
      expect(pickedName(tester), 'Default');
      expect(tester.widget<AppDropdown>(picker).isEnabled, isFalse);
      await scrollAndTap(tester, tileOf('Gmail'));
      expect(api.appRuns.single.templateId, isNull);

      api.templatesError = null;
      await scrollAndTap(tester, find.text('Retry'));
      expect(find.text(loadFailed), findsNothing);
      await pick(tester, 'Work chat');
      expect(pickedName(tester), 'Work chat');
    });

    testWidgets('works with only the keyboard', (tester) async {
      final api = apiWithTemplates();
      await openApps(tester, api);
      for (var i = 0; i < 30 && !isPickerFocused(tester); i++) {
        await press(tester, LogicalKeyboardKey.tab);
      }
      await press(tester, LogicalKeyboardKey.enter);
      await press(tester, LogicalKeyboardKey.arrowDown);
      await press(tester, LogicalKeyboardKey.enter);
      expect(pickedName(tester), 'Work chat');
      expect(isPickerFocused(tester), isTrue);

      // From the picked one over its edit button to the button below all.
      await press(tester, LogicalKeyboardKey.enter);
      for (var i = 0; i < 4; i++) {
        await press(tester, LogicalKeyboardKey.tab);
      }
      await press(tester, LogicalKeyboardKey.enter);
      expect(panel, findsOneWidget);
      expect(isNameFocused(tester), isTrue);

      await press(tester, LogicalKeyboardKey.escape);
      expect(panel, findsNothing);
      expect(isPickerFocused(tester), isTrue);
    });
  });

  group('the menu of a tile', () {
    testWidgets('opens an app with another template just once', (tester) async {
      final api = apiWithTemplates();
      await openApps(tester, api);
      await rightClick(tester, 'Gmail');
      expect(find.text('Open with…'), findsOneWidget);
      expect(find.byType(PopupChoice), findsNWidgets(3));
      expect(api.appRuns, isEmpty);

      await tester.tap(choice('Big browser'));
      await tester.pump(const Duration(seconds: 4));
      await tester.pumpAndSettle();
      expect(find.byType(PopupChoice), findsNothing);
      expect(pickedName(tester), 'Default');
      expect(api.templateSelects, isEmpty);

      await scrollAndTap(tester, tileOf('Gmail'));
      expect(api.appRuns, [
        (serial: pixel.serial, package: gmail.package, templateId: browser.id),
        (serial: pixel.serial, package: gmail.package, templateId: null),
      ]);
    });

    testWidgets('opens at the pointer', (tester) async {
      await openApps(tester, apiWithTemplates());
      final pointer = tester.getTopLeft(tileOf('Gmail')) + const Offset(10, 12);
      await tester.tapAt(
        pointer,
        buttons: kSecondaryButton,
        kind: PointerDeviceKind.mouse,
      );
      await tester.pumpAndSettle();
      final menu = tester.getTopLeft(
        find.ancestor(
          of: find.text('Open with…'),
          matching: find.byType(SingleChildScrollView),
        ),
      );
      expect((menu - pointer).distance, lessThan(8));
    });

    testWidgets('works with only the keyboard', (tester) async {
      final api = apiWithTemplates();
      await openApps(tester, api);
      await tabTo(tester, 'Zalo');
      await press(tester, LogicalKeyboardKey.contextMenu);
      expect(find.byType(PopupChoice), findsNWidgets(3));
      await press(tester, LogicalKeyboardKey.escape);
      expect(find.byType(PopupChoice), findsNothing);

      // The tile has the focus again.
      await tester.sendKeyDownEvent(LogicalKeyboardKey.shiftLeft);
      await press(tester, LogicalKeyboardKey.f10);
      await tester.sendKeyUpEvent(LogicalKeyboardKey.shiftLeft);
      await press(tester, LogicalKeyboardKey.arrowDown);
      await press(tester, LogicalKeyboardKey.arrowDown);
      await press(tester, LogicalKeyboardKey.enter);
      expect(api.appRuns.single.package, zalo.package);
      expect(api.appRuns.single.templateId, chat.id);
    });

    testWidgets('closes, and stays away, while apps cannot be opened', (
      tester,
    ) async {
      final api = apiWithTemplates();
      await openApps(tester, api);
      await rightClick(tester, 'Gmail');
      api.watch.push(const []);
      await tester.pumpAndSettle();
      expect(find.byType(PopupChoice), findsNothing);
      if (tileOf('Gmail').evaluate().isNotEmpty) {
        await rightClick(tester, 'Gmail');
        expect(find.byType(PopupChoice), findsNothing);
      }
    });

    testWidgets('gives Retry its template, whatever is picked meanwhile', (
      tester,
    ) async {
      final api = apiWithTemplates()..appRunError = failure;
      await openApps(tester, api);
      final loads = api.templatesCalls;
      await rightClick(tester, 'Gmail');
      await scrollAndTap(tester, choice('Big browser'));
      expectAnnounced(tester, "Couldn't open Gmail.");
      // The template may be gone.
      expect(api.templatesCalls, greaterThan(loads));

      await pick(tester, 'Work chat');
      api.appRunError = null;
      await scrollAndTap(tester, find.text('Retry'));
      expect(api.appRuns.map((run) => run.templateId), [
        browser.id,
        browser.id,
      ]);
      expect(find.text("Couldn't open Gmail."), findsNothing);
    });
  });

  group('the panel', () {
    testWidgets('creates a template and picks it', (tester) async {
      final api = apiWithTemplates();
      await openApps(tester, api);
      await newTemplate(tester);
      expect(enteredName(tester), isEmpty);
      expect(isNameFocused(tester), isTrue);
      expect(find.text('Delete'), findsNothing);
      for (final title in ['Window', 'App', 'Sound and picture']) {
        expect(find.text(title), findsOneWidget);
      }

      await tester.enterText(nameField, 'Movies');
      await scrollAndTap(tester, find.text('Tablet'));
      await scrollAndTap(tester, find.text('Move to phone'));
      await scrollAndTap(tester, find.text('Restart'));
      expectAnnounced(tester, 'Unsaved work in the app will be lost.');
      await scrollAndTap(tester, find.text('PC window'));
      await scrollAndTap(tester, find.byType(AppSwitch));
      await scrollAndTap(tester, find.byType(AppDropdown).last);
      await scrollAndTap(tester, choice('Balanced'));
      await scrollAndTap(tester, find.text('Save'));

      expect(api.templateSaves.single, (
        id: null,
        draft: const TemplateDraft(
          name: 'Movies',
          settings: TemplateSettings(
            startingSize: StartingSize.tablet,
            onClose: OnClose.move,
            onOpen: OnOpen.restart,
            keyboard: TemplateKeyboard.window,
            audio: false,
            quality: TemplateQuality.balanced,
          ),
        ),
      ));
      expect(panel, findsNothing);
      expect(pickedName(tester), 'Movies');
      expect(
        find.text('Tablet size · Audio off · Balanced quality'),
        findsOneWidget,
      );
      expect(isPickerFocused(tester), isTrue);
    });

    testWidgets('edits a template without picking it', (tester) async {
      final api = apiWithTemplates();
      await openApps(tester, api);
      await edit(tester, 'Work chat');
      expect(enteredName(tester), 'Work chat');
      expect(
        find.text('Unsaved work in the app will be lost.'),
        findsOneWidget,
      );
      await scrollAndTap(tester, find.text('Resume'));
      expect(find.text('Unsaved work in the app will be lost.'), findsNothing);
      await tester.enterText(nameField, 'Chat');
      await tester.testTextInput.receiveAction(TextInputAction.done);
      await tester.pumpAndSettle();

      expect(api.templateSaves.single, (
        id: chat.id,
        draft: const TemplateDraft(name: 'Chat'),
      ));
      expect(panel, findsNothing);
      expect(pickedName(tester), 'Default');
      await openPicker(tester);
      expect(choice('Chat'), findsOneWidget);
    });

    testWidgets('closes without saving, but not with a click outside', (
      tester,
    ) async {
      final api = apiWithTemplates();
      await openApps(tester, api);
      final closings = <Future<void> Function()>[
        () => scrollAndTap(tester, find.text('Cancel')),
        () => scrollAndTap(tester, find.byTooltip('Close')),
        () => press(tester, LogicalKeyboardKey.escape),
      ];
      for (final close in closings) {
        await newTemplate(tester);
        expect(enteredName(tester), isEmpty);
        await tester.enterText(nameField, 'Movies');
        await tester.tapAt(const Offset(20, 20));
        await tester.pumpAndSettle();
        expect(enteredName(tester), 'Movies');

        await close();
        expect(panel, findsNothing);
        expect(isPickerFocused(tester), isTrue);
      }
      expect(api.templateSaves, isEmpty);
      expect(find.text('Apps · Pixel 8'), findsOneWidget);
    });

    testWidgets('keeps the focus while it is open', (tester) async {
      await openApps(tester, apiWithTemplates());
      await newTemplate(tester);
      for (var i = 0; i < 40; i++) {
        await press(tester, LogicalKeyboardKey.tab);
        final focused = FocusManager.instance.primaryFocus!.context!;
        expect(ModalRoute.of(focused)!.isFirst, isFalse, reason: 'Tab $i');
      }
    });

    testWidgets('explains a name that is missing or taken', (tester) async {
      final api = apiWithTemplates();
      await openApps(tester, api);
      await newTemplate(tester);
      await scrollAndTap(tester, find.text('Tablet'));
      await press(tester, LogicalKeyboardKey.tab);
      expect(isNameFocused(tester), isFalse);
      await scrollAndTap(tester, find.text('Save'));
      expect(find.text('Enter a name.'), findsOneWidget);
      expect(isNameFocused(tester), isTrue);
      expect(api.templateSaves, isEmpty);

      await tester.enterText(nameField, 'work CHAT');
      await tester.pumpAndSettle();
      expect(find.text('Enter a name.'), findsNothing);
      const taken = 'A template with this name exists.';
      for (var i = 0; i < 2; i++) {
        await scrollAndTap(tester, find.text('Save'));
        expect(find.text(taken), findsOneWidget);
        expect(isNameFocused(tester), isTrue);
        expect(enteredName(tester), 'work CHAT');
      }
      final data = tester.getSemantics(nameField).getSemanticsData();
      expect(data.hint, taken);
      expect(data.flagsCollection.isLiveRegion, isTrue);

      await tester.enterText(nameField, 'Movies');
      await tester.pumpAndSettle();
      expect(find.text(taken), findsNothing);
      await scrollAndTap(tester, find.text('Save'));
      expect(
        api.templateSaves.last.draft.settings.startingSize,
        StartingSize.tablet,
      );
      expect(pickedName(tester), 'Movies');
    });

    testWidgets('keeps the input when saving fails', (tester) async {
      final api = apiWithTemplates()..templateSaveError = failure;
      await openApps(tester, api);
      await newTemplate(tester);
      await tester.enterText(nameField, 'Movies');
      await scrollAndTap(tester, find.text('Save'));
      expectAnnounced(tester, saveFailed);
      expect(enteredName(tester), 'Movies');

      api.templateSaveError = null;
      await scrollAndTap(tester, find.text('Save'));
      expect(panel, findsNothing);
      expect(pickedName(tester), 'Movies');
    });

    testWidgets('saves once for impatient clicks', (tester) async {
      final api = apiWithTemplates();
      final gate = api.templateSaveGate = Completer<void>();
      await openApps(tester, api);
      await newTemplate(tester);
      await tester.enterText(nameField, 'Movies');
      for (var i = 0; i < 3; i++) {
        await tester.tap(find.text('Save'));
        await tester.pump(const Duration(milliseconds: 100));
      }
      expectAnnounced(tester, 'Saving…');
      gate.complete();
      await tester.pumpAndSettle();
      expect(api.templateSaves, hasLength(1));
      expect(panel, findsNothing);
      expect(find.text('Apps · Pixel 8'), findsOneWidget);
    });

    testWidgets('keeps the input while the service is away', (tester) async {
      final api = apiWithTemplates();
      final sidecar = FakeSidecar(const SidecarRunning());
      await openApps(tester, api, sidecar: sidecar);
      await newTemplate(tester);
      await tester.enterText(nameField, 'Movies');
      await scrollAndTap(tester, find.text('Tablet'));

      sidecar.become(const SidecarFailed(SidecarFailure.filesMissing));
      await tester.pumpAndSettle();
      expect(enteredName(tester), 'Movies');
      sidecar.become(const SidecarRunning());
      await tester.pumpAndSettle();
      expect(enteredName(tester), 'Movies');

      await scrollAndTap(tester, find.text('Save'));
      expect(panel, findsNothing);
      expect(
        api.templateSaves.single.draft.settings.startingSize,
        StartingSize.tablet,
      );
      expect(pickedName(tester), 'Movies');
    });

    testWidgets('deletes a template after asking', (tester) async {
      final api = apiWithTemplates(selectedId: chat.id);
      await openApps(tester, api);
      await edit(tester, 'Work chat');
      await tester.enterText(nameField, 'Movies');

      await scrollAndTap(tester, find.text('Delete'));
      expect(find.text('Delete “Work chat”?'), findsOneWidget);
      // Enter chooses Cancel at first.
      await press(tester, LogicalKeyboardKey.enter);
      expect(find.text('Delete “Work chat”?'), findsNothing);
      await scrollAndTap(tester, find.text('Delete'));
      await press(tester, LogicalKeyboardKey.escape);
      expect(find.text('Delete “Work chat”?'), findsNothing);
      expect(enteredName(tester), 'Movies');
      expect(api.templateDeletes, isEmpty);

      await scrollAndTap(tester, find.text('Delete'));
      await scrollAndTap(tester, find.text('Delete').last);
      expect(api.templateDeletes, [chat.id]);
      expect(panel, findsNothing);
      expect(pickedName(tester), 'Default');
      await openPicker(tester);
      expect(choice('Work chat'), findsNothing);
      expect(choice('Big browser'), findsOneWidget);
    });

    testWidgets('stays when deleting fails', (tester) async {
      final api = apiWithTemplates()..templateDeleteError = failure;
      await openApps(tester, api);
      await edit(tester, 'Work chat');
      await scrollAndTap(tester, find.text('Delete'));
      await scrollAndTap(tester, find.text('Delete').last);
      expectAnnounced(tester, "Couldn't delete the template. Try again.");
      expect(enteredName(tester), 'Work chat');
    });

    testWidgets('slides in, unless the system asks for less motion', (
      tester,
    ) async {
      await openApps(tester, apiWithTemplates());
      for (final isReduced in [false, true]) {
        tester.platformDispatcher.accessibilityFeaturesTestValue =
            FakeAccessibilityFeatures(disableAnimations: isReduced);
        addTearDown(
          tester.platformDispatcher.clearAccessibilityFeaturesTestValue,
        );
        await tester.pumpAndSettle();
        await openPicker(tester);
        await tester.tap(find.text('New template'));
        await tester.pump();
        await tester.pump(const Duration(milliseconds: 50));
        final early = tester.getTopLeft(find.byTooltip('Close')).dx;
        await tester.pumpAndSettle();
        final late = tester.getTopLeft(find.byTooltip('Close')).dx;
        expect(early, isReduced ? late : greaterThan(late));
        await press(tester, LogicalKeyboardKey.escape);
      }
    });

    testWidgets('is 420 wide, or as wide as a narrow window', (tester) async {
      await openApps(tester, apiWithTemplates());
      await newTemplate(tester);
      final content = find
          .descendant(of: panel, matching: find.byType(Material))
          .first;
      expect(tester.getSize(content).width, 420);
      tester.view.physicalSize = const Size(590, 800);
      await tester.pumpAndSettle();
      expect(tester.getSize(content).width, 590);
    });
  });

  group('in a narrow window with 2x text and a long name', () {
    final longName = 'Wide' * 10;
    final long = AppTemplate(id: 3, name: longName, settings: chat.settings);

    Future<FakeSidecarApi> openNarrow(WidgetTester tester) async {
      final api = apiWith()
        ..templates = TemplateList(
          templates: [AppTemplate.builtIn, long],
          selectedId: long.id,
        );
      useNarrowWindowWithLargeText(tester);
      await pumpApp(tester, api);
      await scrollAndTap(tester, find.text('Apps'));
      return api;
    }

    testWidgets('everything can be used', (tester) async {
      final api = await openNarrow(tester);
      await pick(tester, 'Default');
      await pick(tester, longName);
      expect(api.templateSelects, [0, long.id]);

      await rightClick(tester, 'Gmail');
      await scrollAndTap(tester, choice(longName));
      expect(api.appRuns.single.templateId, long.id);
      await tester.pump(const Duration(seconds: 4));

      api.templateSaveError = failure;
      await edit(tester, longName);
      for (final text in [
        'Phone',
        '1440p',
        'Move to phone',
        'PC window',
        'Save',
      ]) {
        await scrollAndTap(tester, find.text(text).first);
      }
      expect(find.text(saveFailed), findsOneWidget);
      await tester.enterText(nameField, '');
      await tester.pumpAndSettle();
      await scrollAndTap(tester, find.text('Save'));
      expect(find.text('Enter a name.'), findsOneWidget);

      await scrollAndTap(tester, find.text('Delete'));
      await scrollAndTap(tester, find.text('Delete').last);
      expect(api.templateDeletes, [long.id]);
      expect(pickedName(tester), 'Default');
    });

    testWidgets('the failures fit', (tester) async {
      final api = apiWith()..templatesError = failure;
      useNarrowWindowWithLargeText(tester);
      await pumpApp(tester, api);
      await scrollAndTap(tester, find.text('Apps'));
      await scrollTo(tester, find.text(loadFailed));
      api
        ..templatesError = null
        ..templateSelectError = failure;
      await scrollAndTap(tester, find.text('Retry'));
      await pick(tester, 'Default');
      expect(find.textContaining("Couldn't save this choice"), findsOneWidget);
    });
  });
}
