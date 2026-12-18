import 'package:descpy_app/core/ui/tokens.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mix/mix.dart';

/// Gives the tokens their values, taken from the Material theme above it.
///
/// Mix's own `MixScope.withMaterial` can't do this: it reads the theme of the
/// deprecated `flutter/material.dart`, which this app doesn't use.
class AppTheme extends StatelessWidget {
  const AppTheme({required this.child, super.key});

  static const _seedColor = Color(0xFF1F7A5C);

  // Success and warning colors, which Material's `ColorScheme` does not have.
  static final _lightStatusColors = {
    $ready: const Color(0xFF1B7F3B),
    $issue: const Color(0xFFB45309),
    $issueContainer: const Color(0xFFFFF1D0),
    $onIssueContainer: const Color(0xFF4A2B00),
  };
  static final _darkStatusColors = {
    $ready: const Color(0xFF6FD58B),
    $issue: const Color(0xFFF5B544),
    $issueContainer: const Color(0xFF3A2A0A),
    $onIssueContainer: const Color(0xFFFFE3B0),
  };

  static ThemeData materialTheme(Brightness brightness) => ThemeData(
    colorScheme: ColorScheme.fromSeed(
      seedColor: _seedColor,
      brightness: brightness,
    ),
  );

  final Widget child;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final colors = theme.colorScheme;
    final texts = theme.textTheme;
    return MixScope(
      colors: {
        $accent: colors.primary,
        $onAccent: colors.onPrimary,
        $text: colors.onSurface,
        $textMuted: colors.onSurfaceVariant,
        $outline: colors.outline,
        $softOutline: colors.outlineVariant,
        $card: colors.surfaceContainer,
        $selectedCard: colors.secondaryContainer,
        $danger: colors.error,
        $tooltip: colors.inverseSurface,
        $onTooltip: colors.onInverseSurface,
        ...switch (theme.brightness) {
          Brightness.light => _lightStatusColors,
          Brightness.dark => _darkStatusColors,
        },
      },
      textStyles: {
        $appNameText: texts.displaySmall!,
        $headingText: texts.titleLarge!,
        $titleText: texts.titleMedium!,
        $bodyText: texts.bodyMedium!,
        $labelText: texts.labelLarge!,
        $smallText: texts.bodySmall!,
      },
      spaces: {$spaceSmall: 8, $spaceMedium: 16},
      child: child,
    );
  }
}
