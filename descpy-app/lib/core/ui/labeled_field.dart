import 'package:descpy_app/core/ui/tokens.dart';
import 'package:flutter/widgets.dart';
import 'package:mix/mix.dart';

/// A label beside its control on wide windows, and above it on narrow ones.
class LabeledField extends StatelessWidget {
  const LabeledField({
    required this.label,
    required this.child,
    this.trailing,
    this.hint,
    super.key,
  });

  static const _minWideWidth = 560.0;
  static const _nameWidth = 180.0;
  static const _rowHeight = 40.0;

  static final _nameStyle = TextStyler()
      .style($labelText.mix())
      .color($textMuted());
  static final _hintStyle = TextStyler()
      .style($smallText.mix())
      .color($textMuted());

  final String label;
  final Widget child;

  /// Optional control shown next to [label], such as a refresh icon button.
  final Widget? trailing;

  /// Optional live-region status text shown below [child].
  final String? hint;

  @override
  Widget build(BuildContext context) {
    final scale = MediaQuery.textScalerOf(context).scale(1);
    return LayoutBuilder(
      builder: (context, constraints) {
        final isWide = constraints.maxWidth >= _minWideWidth * scale;
        if (!isWide) {
          return Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [_header(), _body()],
          );
        }
        return Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            SizedBox(width: _nameWidth * scale, child: _header()),
            Expanded(child: _body()),
          ],
        );
      },
    );
  }

  Widget _header() {
    return ConstrainedBox(
      constraints: const BoxConstraints(minHeight: _rowHeight),
      child: Row(
        children: [
          // The control inside `child` already carries this label for screen readers.
          Flexible(
            child: ExcludeSemantics(
              child: StyledText(label, style: _nameStyle),
            ),
          ),
          ?trailing,
        ],
      ),
    );
  }

  Widget _body() {
    final hint = this.hint;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        child,
        if (hint != null)
          Semantics(
            liveRegion: true,
            child: StyledText(hint, style: _hintStyle),
          ),
      ],
    );
  }
}
