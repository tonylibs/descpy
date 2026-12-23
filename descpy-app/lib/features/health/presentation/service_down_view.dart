import 'package:descpy_app/core/domain/sidecar_state.dart';
import 'package:descpy_app/core/sidecar/sidecar_provider.dart';
import 'package:descpy_app/core/ui/tokens.dart';
import 'package:descpy_app/features/health/presentation/retry_button.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:mix/mix.dart';

class ServiceDownView extends ConsumerWidget {
  const ServiceDownView({super.key});

  static const _messageWidth = 480.0;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final explanation = switch (ref.watch(sidecarProvider)) {
      SidecarFailed(:final reason) => _explain(reason),
      _ => null,
    };
    return Column(
      mainAxisAlignment: MainAxisAlignment.center,
      children: [
        ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: _messageWidth),
          child: _message(explanation),
        ),
        const SizedBox(height: 20),
        RetryButton(
          // Also replaces a sidecar that runs but doesn't answer.
          beforeCheck: ref.read(sidecarProvider.notifier).startAgain,
        ),
      ],
    );
  }

  static String _explain(SidecarFailure reason) => switch (reason) {
    SidecarFailure.filesMissing =>
      "Some of descpy's files are missing. Extract the whole download again, "
          'and keep its folders together.',
    SidecarFailure.couldNotStart =>
      "It couldn't start. Try again. If that doesn't help, restart your "
          'computer.',
    SidecarFailure.keptStopping =>
      "It stopped several times. Try again. If that doesn't help, restart "
          'descpy.',
  };

  Widget _message(String? explanation) {
    // Read out as one message when the view appears.
    return MergeSemantics(
      child: Semantics(
        liveRegion: true,
        child: Column(
          children: [
            StyledText(
              "descpy service isn't running",
              style: TextStyler().style($headingText.mix()).textAlign(.center),
            ),
            if (explanation != null) ...[
              const SizedBox(height: 8),
              StyledText(
                explanation,
                style: TextStyler().style($bodyText.mix()).textAlign(.center),
              ),
            ],
          ],
        ),
      ),
    );
  }
}
