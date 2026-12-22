import 'package:descpy_app/core/ui/tokens.dart';
import 'package:flutter/widgets.dart';
import 'package:mix/mix.dart';

/// A text in place of a list, announced to screen readers when it changes.
class MessageBox extends StatelessWidget {
  const MessageBox(this.text, {super.key});

  static final _boxStyle = BoxStyler()
      .width(double.infinity)
      .padding(.symmetric(horizontal: $spaceMedium(), vertical: 32))
      .borderRadius(.circular(12))
      .border(.all(.color($softOutline())));
  static final _textStyle = TextStyler()
      .style($bodyText.mix())
      .color($textMuted())
      .textAlign(.center);

  final String text;

  @override
  Widget build(BuildContext context) {
    return Box(
      style: _boxStyle,
      child: Semantics(
        liveRegion: true,
        child: StyledText(text, style: _textStyle),
      ),
    );
  }
}
