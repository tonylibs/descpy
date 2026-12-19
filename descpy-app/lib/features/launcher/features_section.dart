import 'package:descpy_app/core/api/feature.dart';
import 'package:descpy_app/core/health/health_providers.dart';
import 'package:descpy_app/core/ui/app_button.dart';
import 'package:descpy_app/core/ui/button_styles.dart';
import 'package:descpy_app/core/ui/tokens.dart';
import 'package:descpy_app/features/launcher/feature_card.dart';
import 'package:descpy_app/features/launcher/feature_providers.dart';
import 'package:descpy_app/features/launcher/option_field.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:mix/mix.dart';

/// What descpy can run, and the options of the chosen feature. Empty while
/// descpy isn't ready.
class FeaturesSection extends ConsumerWidget {
  const FeaturesSection({super.key});

  static const _maxWidth = 720.0;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    // Watched only while ready, as `featuresProvider` asks for.
    if (!ref.watch(canMirrorProvider)) return const SizedBox.shrink();

    return ConstrainedBox(
      constraints: const BoxConstraints(maxWidth: _maxWidth),
      child: switch (ref.watch(featuresProvider)) {
        // Comes first: loading again keeps the previous error.
        AsyncValue(isLoading: true) => const _Message('Loading features…'),
        AsyncValue(hasError: true) => _Failure(
          onRetry: () => ref.invalidate(featuresProvider),
        ),
        AsyncValue(:final value) => _Features(value ?? const []),
      },
    );
  }
}

class _Features extends ConsumerWidget {
  const _Features(this.features);

  final List<Feature> features;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final chosen = ref.watch(chosenFeatureProvider);
    if (chosen == null) return const SizedBox.shrink();
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        FeatureCards(
          features: features,
          chosen: chosen,
          onChoose: ref.read(chosenFeatureIdProvider.notifier).choose,
        ),
        const SizedBox(height: 16),
        for (final option in ref.watch(shownOptionsProvider))
          OptionField(
            key: ValueKey((chosen.id, option.id)),
            option: option,
            onPick: (value) => ref.read(pickedValuesProvider.notifier).pick((
              featureId: chosen.id,
              optionId: option.id,
            ), value),
            onRefresh: () {
              if (option.request case final request?) {
                ref.invalidate(choicesProvider(request));
              }
            },
          ),
      ],
    );
  }
}

class _Failure extends StatelessWidget {
  const _Failure({required this.onRetry});

  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) {
    return Wrap(
      spacing: 16,
      runSpacing: 8,
      crossAxisAlignment: WrapCrossAlignment.center,
      children: [
        const _Message("Couldn't load what descpy can do."),
        AppButton(
          label: 'Try again',
          style: outlinedButtonStyle($accent),
          onPressed: onRetry,
        ),
      ],
    );
  }
}

/// Announced to screen readers when it appears.
class _Message extends StatelessWidget {
  const _Message(this.text);

  static final _style = TextStyler().style($bodyText.mix()).color($textMuted());

  final String text;

  @override
  Widget build(BuildContext context) =>
      Semantics(liveRegion: true, child: StyledText(text, style: _style));
}
