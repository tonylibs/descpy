import 'package:descpy_app/core/presentation/load_status.dart';
import 'package:descpy_app/core/ui/app_button.dart';
import 'package:descpy_app/core/ui/app_dropdown.dart';
import 'package:descpy_app/core/ui/app_icon_button.dart';
import 'package:descpy_app/core/ui/app_popup.dart';
import 'package:descpy_app/core/ui/button_styles.dart';
import 'package:descpy_app/core/ui/labeled_field.dart';
import 'package:descpy_app/core/ui/tokens.dart';
import 'package:descpy_app/features/apps/domain/app_template.dart';
import 'package:descpy_app/features/apps/presentation/apps_messages.dart';
import 'package:descpy_app/features/apps/presentation/bloc/templates_bloc.dart';
import 'package:descpy_app/features/apps/presentation/template_labels.dart';
import 'package:descpy_app/features/apps/presentation/template_panel.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:material_ui/material_ui.dart' show Icons;

/// The template that a click on an app opens it with, and the way to change it.
class TemplatePicker extends StatefulWidget {
  const TemplatePicker({super.key});

  @override
  State<TemplatePicker> createState() => _TemplatePickerState();
}

class _TemplatePickerState extends State<TemplatePicker> {
  static const _popupWidth = 320.0;
  static const _editButtonWidth = 40.0;

  final _pickedFocusNode = FocusNode(debugLabel: 'TemplatePicker picked');

  @override
  void dispose() {
    _pickedFocusNode.dispose();
    super.dispose();
  }

  void _send(TemplatesEvent event) => context.read<TemplatesBloc>().add(event);

  @override
  Widget build(BuildContext context) {
    // The editor isn't shown here, and changes with every key.
    return BlocConsumer<TemplatesBloc, TemplatesState>(
      listenWhen: (previous, current) =>
          previous.editor == null && current.editor != null,
      listener: (context, _) => showTemplatePanel(context),
      buildWhen: (previous, current) =>
          previous.loaded != current.loaded ||
          previous.status != current.status ||
          previous.isPickUnsaved != current.isPickUnsaved,
      builder: (context, state) {
        final picked = state.list.selected;
        final hasLoaded = state.loaded != null;
        return Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            LabeledField(
              label: 'Open with',
              hint: picked.settings.summary,
              child: AppDropdown(
                label: 'Open with',
                value: picked.name,
                popupWidth: _popupWidth,
                initialFocusNode: _pickedFocusNode,
                isEnabled: hasLoaded,
                popupBuilder: (_, close) => _choices(state, picked, close),
              ),
            ),
            if (state.isPickUnsaved)
              const AppsFailure(
                "Couldn't save this choice. It applies until descpy is closed.",
              ),
            if (!hasLoaded && state.status == LoadStatus.failed)
              AppsFailure(
                "Couldn't load your templates. Apps open with Default.",
                onRetry: () => _send(const TemplatesRefreshRequested()),
              ),
          ],
        );
      },
    );
  }

  Widget _choices(
    TemplatesState state,
    AppTemplate picked,
    VoidCallback close,
  ) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      spacing: 4,
      children: [
        for (final template in state.list.templates)
          Row(
            key: ValueKey(template.id),
            spacing: 4,
            children: [
              Expanded(
                child: PopupChoice(
                  label: template.name,
                  isSelected: template.id == picked.id,
                  focusNode: template.id == picked.id ? _pickedFocusNode : null,
                  onSelect: () {
                    close();
                    // Also if it is picked already: saving that may have failed.
                    _send(TemplatePicked(template));
                  },
                ),
              ),
              if (template.isBuiltIn)
                const SizedBox(width: _editButtonWidth)
              else
                AppIconButton(
                  icon: Icons.edit,
                  tooltip: 'Edit ${template.name}',
                  onPressed: () {
                    close();
                    _send(TemplateEditorOpened(template));
                  },
                ),
            ],
          ),
        const SizedBox(height: 4),
        AppButton(
          label: 'New template',
          leadingIcon: Icons.add,
          style: outlinedButtonStyle($accent),
          onPressed: () {
            close();
            _send(const TemplateEditorOpened());
          },
        ),
      ],
    );
  }
}
