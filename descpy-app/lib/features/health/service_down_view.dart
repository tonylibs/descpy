import 'package:descpy_app/core/ui/tokens.dart';
import 'package:descpy_app/features/health/retry_button.dart';
import 'package:flutter/widgets.dart';
import 'package:mix/mix.dart';

class ServiceDownView extends StatelessWidget {
  const ServiceDownView({super.key});

  @override
  Widget build(BuildContext context) {
    return Column(
      mainAxisAlignment: MainAxisAlignment.center,
      children: [
        Semantics(
          liveRegion: true,
          child: StyledText(
            "descpy service isn't running",
            style: TextStyler().style($headingText.mix()).textAlign(.center),
          ),
        ),
        const SizedBox(height: 20),
        const RetryButton(),
      ],
    );
  }
}
