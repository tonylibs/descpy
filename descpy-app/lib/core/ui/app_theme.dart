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

  // In the order of `$letterTileColors`: the tile, then its letter.
  static const _lightLetterTiles = [
    (Color(0xFFCDE9D8), Color(0xFF14532D)),
    (Color(0xFFD3E3FC), Color(0xFF1E3A8A)),
    (Color(0xFFE5DDFB), Color(0xFF4C1D95)),
    (Color(0xFFFADAE6), Color(0xFF831843)),
    (Color(0xFFFBE4BF), Color(0xFF78350F)),
    (Color(0xFFC8EAED), Color(0xFF134E4A)),
  ];
  static const _darkLetterTiles = [
    (Color(0xFF1F4A35), Color(0xFFBFEFD3)),
    (Color(0xFF22407A), Color(0xFFD3E2FF)),
    (Color(0xFF46307E), Color(0xFFE6DCFF)),
    (Color(0xFF6B2447), Color(0xFFFFD7E6)),
    (Color(0xFF63400F), Color(0xFFFFE3B5)),
    (Color(0xFF17494D), Color(0xFFC4EEF1)),
  ];

  static Map<ColorToken, Color> _letterTiles(List<(Color, Color)> values) => {
    for (final (index, token) in $letterTileColors.indexed) ...{
      token.tile: values[index].$1,
      token.letter: values[index].$2,
    },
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
          Brightness.light => {
            ..._lightStatusColors,
            ..._letterTiles(_lightLetterTiles),
          },
          Brightness.dark => {
            ..._darkStatusColors,
            ..._letterTiles(_darkLetterTiles),
          },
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
