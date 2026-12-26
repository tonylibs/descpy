import 'package:descpy_app/core/ui/app_button.dart';
import 'package:descpy_app/core/ui/app_dialogs.dart';
import 'package:descpy_app/core/ui/app_icon_button.dart';
import 'package:descpy_app/core/ui/app_text_field.dart';
import 'package:descpy_app/core/ui/button_styles.dart';
import 'package:descpy_app/core/ui/labeled_field.dart';
import 'package:descpy_app/core/ui/tokens.dart';
import 'package:descpy_app/features/apps/presentation/apps_messages.dart';
import 'package:descpy_app/features/apps/presentation/bloc/templates_bloc.dart';
import 'package:descpy_app/features/apps/presentation/template_labels.dart';
import 'package:descpy_app/features/apps/presentation/template_settings_form.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:material_ui/material_ui.dart' show Icons;
import 'package:mix/mix.dart';

/// Shows the open editor of the [TemplatesBloc] until it is closed.
///
/// The panel is a page of its own, so it stays while another view replaces the
/// page behind it, for example because the service stopped.
Future<void> showTemplatePanel(BuildContext context) {
  final bloc = context.read<TemplatesBloc>();
  return showSidePanel(
    context,
    semanticLabel: _titleOf(bloc.state.editor),
    onDismiss: () => bloc.add(const TemplateEditorClosed()),
    // The page of the panel isn't below the one that has the bloc.
    builder: (_) =>
        BlocProvider.value(value: bloc, child: const _TemplatePanel()),
  );
}

String _titleOf(TemplateEditor? editor) =>
    editor?.original == null ? 'New template' : 'Edit template';

class _TemplatePanel extends StatefulWidget {
  const _TemplatePanel();

  @override
  State<_TemplatePanel> createState() => _TemplatePanelState();
}

class _TemplatePanelState extends State<_TemplatePanel> {
  // With less room, the title and the buttons scroll with the rest.
  static const _minTallWindow = 480.0;

  static const _padding = EdgeInsets.symmetric(horizontal: 24, vertical: 16);

  late final _name = TextEditingController(
    text: context.read<TemplatesBloc>().state.editor?.draft.name,
  );
  final _nameFocusNode = FocusNode(debugLabel: 'Template name');
  var _isClosing = false;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted) _nameFocusNode.requestFocus();
    });
  }

  @override
  void dispose() {
    _name.dispose();
    _nameFocusNode.dispose();
    super.dispose();
  }

  void _send(TemplatesEvent event) => context.read<TemplatesBloc>().add(event);

  void _onChanged(BuildContext context, TemplatesState state) {
    if (state.editor != null) return _nameFocusNode.requestFocus();
    if (_isClosing) return;
    _isClosing = true;
    Navigator.of(context).pop();
  }

  Future<void> _delete(String name) async {
    final isConfirmed = await confirm(
      context,
      title: 'Delete “$name”?',
      text: "This can't be undone. Open windows stay open.",
      action: 'Delete',
    );
    if (isConfirmed && mounted) _send(const TemplateDeleteRequested());
  }

  @override
  Widget build(BuildContext context) {
    return BlocConsumer<TemplatesBloc, TemplatesState>(
      // When the editor closed, or the name was rejected.
      listenWhen: (previous, current) =>
          previous.editor != null &&
          (current.editor == null ||
              current.editor!.rejections > previous.editor!.rejections),
      listener: _onChanged,
      // Keeps showing the last state while the panel slides out.
      buildWhen: (previous, current) =>
          current.editor != null && previous.editor != current.editor,
      builder: (context, state) => switch (state.editor) {
        final editor? => _panel(editor),
        null => const SizedBox.shrink(),
      },
    );
  }

  Widget _panel(TemplateEditor editor) {
    final scale = MediaQuery.textScalerOf(context).scale(1);
    final isTall = MediaQuery.sizeOf(context).height >= _minTallWindow * scale;
    final header = Padding(padding: _padding, child: _header(editor));
    final form = Padding(
      padding: const EdgeInsets.symmetric(horizontal: 24),
      child: _form(editor),
    );
    final footer = Padding(padding: _padding, child: _footer(editor));
    if (!isTall) {
      return SingleChildScrollView(
        child: Column(children: [header, form, footer]),
      );
    }
    return Column(
      children: [
        header,
        Expanded(child: SingleChildScrollView(child: form)),
        footer,
      ],
    );
  }

  Widget _header(TemplateEditor editor) {
    return Row(
      children: [
        Expanded(
          child: Semantics(
            header: true,
            child: StyledText(
              _titleOf(editor),
              style: TextStyler().style($headingText.mix()).color($text()),
            ),
          ),
        ),
        AppIconButton(
          icon: Icons.close,
          tooltip: 'Close',
          onPressed: () => _send(const TemplateEditorClosed()),
        ),
      ],
    );
  }

  Widget _form(TemplateEditor editor) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        LabeledField(
          label: 'Name',
          child: AppTextField(
            label: 'Name',
            placeholder: '',
            controller: _name,
            focusNode: _nameFocusNode,
            errorText: editor.nameError?.text,
            onChanged: (name) => _send(TemplateNameChanged(name)),
            onSubmitted: () => _send(const TemplateSaveRequested()),
          ),
        ),
        TemplateSettingsForm(
          settings: editor.draft.settings,
          onChanged: (settings) => _send(TemplateSettingsChanged(settings)),
        ),
      ],
    );
  }

  Widget _footer(TemplateEditor editor) {
    final original = editor.original;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      spacing: 8,
      children: [
        ?_message(editor.status),
        SizedBox(
          width: double.infinity,
          child: Wrap(
            alignment: original == null
                ? WrapAlignment.end
                : WrapAlignment.spaceBetween,
            spacing: 8,
            runSpacing: 8,
            children: [
              if (original != null)
                AppButton(
                  label: 'Delete',
                  style: outlinedButtonStyle($danger),
                  onPressed: () => _delete(original.name),
                ),
              Wrap(
                spacing: 8,
                runSpacing: 8,
                children: [
                  AppButton(
                    label: 'Cancel',
                    style: outlinedButtonStyle($text),
                    onPressed: () => _send(const TemplateEditorClosed()),
                  ),
                  // Stays enabled while saving, so that it keeps the focus. The
                  // bloc ignores further clicks.
                  AppButton(
                    label: 'Save',
                    style: primaryButtonStyle,
                    onPressed: () => _send(const TemplateSaveRequested()),
                  ),
                ],
              ),
            ],
          ),
        ),
      ],
    );
  }

  Widget? _message(TemplateEditorStatus status) => switch (status) {
    TemplateEditorStatus.editing => null,
    TemplateEditorStatus.saving => const AppsStatus('Saving…'),
    TemplateEditorStatus.deleting => const AppsStatus('Deleting…'),
    TemplateEditorStatus.saveFailed => const AppsFailure(
      "Couldn't save the template. Try again.",
    ),
    TemplateEditorStatus.deleteFailed => const AppsFailure(
      "Couldn't delete the template. Try again.",
    ),
  };
}
