import 'package:descpy_app/core/ui/tokens.dart';
import 'package:flutter/widgets.dart';
import 'package:mix/mix.dart';

/// What the user can do in the camera window, which descpy doesn't draw itself.
class CameraHints extends StatelessWidget {
  const CameraHints({super.key});

  // scrcpy calls this key MOD; it is the left Alt key unless changed.
  static const _shortcuts = {
    'Left Alt + Up or Down arrow': 'Zoom in or out',
    'Left Alt + T': 'Turn the flashlight on',
    'Left Alt + Shift + T': 'Turn the flashlight off',
  };
  static const _videoCalls =
      "Windows doesn't list the phone as a webcam. For video calls, capture the "
      'camera window in OBS and start its virtual camera.';
  static const _keysWidth = 220.0;

  static final _headerStyle = TextStyler().style($labelText.mix());
  static final _keysStyle = TextStyler()
      .style($smallText.mix())
      .color($text())
      .fontWeight(.w600);
  static final _textStyle = TextStyler()
      .style($smallText.mix())
      .color($textMuted());

  @override
  Widget build(BuildContext context) {
    final scale = MediaQuery.textScalerOf(context).scale(1);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      spacing: 6,
      children: [
        Semantics(
          header: true,
          child: StyledText('In the camera window', style: _headerStyle),
        ),
        for (final MapEntry(key: keys, value: effect) in _shortcuts.entries)
          MergeSemantics(
            // Wraps so that the effect moves below the keys in a narrow window.
            child: Wrap(
              children: [
                ConstrainedBox(
                  constraints: BoxConstraints(minWidth: _keysWidth * scale),
                  child: StyledText(keys, style: _keysStyle),
                ),
                StyledText(effect, style: _textStyle),
              ],
            ),
          ),
        StyledText(_videoCalls, style: _textStyle),
      ],
    );
  }
}
