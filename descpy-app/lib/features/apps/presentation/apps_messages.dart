import 'package:descpy_app/core/ui/app_button.dart';
import 'package:descpy_app/core/ui/button_styles.dart';
import 'package:descpy_app/core/ui/tokens.dart';
import 'package:flutter/widgets.dart';
import 'package:mix/mix.dart';

/// A short text that screen readers announce when it appears or changes.
class AppsStatus extends StatelessWidget {
  const AppsStatus(this.text, {super.key});

  static final style = TextStyler().style($bodyText.mix()).color($textMuted());

  final String text;

  @override
  Widget build(BuildContext context) =>
      Semantics(liveRegion: true, child: StyledText(text, style: style));
}

/// What went wrong, with a way to try again if there is one.
class AppsFailure extends StatelessWidget {
  const AppsFailure(this.text, {this.onRetry, super.key});

  static final _style = TextStyler().style($bodyText.mix()).color($danger());

  final String text;

  final VoidCallback? onRetry;

  @override
  Widget build(BuildContext context) {
    final onRetry = this.onRetry;
    return Padding(
      padding: const EdgeInsets.only(top: 8),
      child: SizedBox(
        width: double.infinity,
        child: Wrap(
          crossAxisAlignment: WrapCrossAlignment.center,
          spacing: 16,
          runSpacing: 8,
          children: [
            Semantics(liveRegion: true, child: StyledText(text, style: _style)),
            if (onRetry != null)
              AppButton(
                label: 'Retry',
                style: outlinedButtonStyle($accent),
                onPressed: onRetry,
              ),
          ],
        ),
      ),
    );
  }
}
