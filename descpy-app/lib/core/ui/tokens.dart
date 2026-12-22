import 'package:mix/mix.dart';

// The names of the app's colors and text styles. `AppTheme` supplies their
// values for light and dark mode.

const $accent = ColorToken('accent');
const $onAccent = ColorToken('onAccent');
const $text = ColorToken('text');
const $textMuted = ColorToken('textMuted');
const $outline = ColorToken('outline');
const $softOutline = ColorToken('softOutline');
const $card = ColorToken('card');
const $selectedCard = ColorToken('selectedCard');
const $danger = ColorToken('danger');
const $tooltip = ColorToken('tooltip');
const $onTooltip = ColorToken('onTooltip');
const $ready = ColorToken('ready');
const $issue = ColorToken('issue');
const $issueContainer = ColorToken('issueContainer');
const $onIssueContainer = ColorToken('onIssueContainer');

/// The background and the letter color of each kind of letter tile.
const $letterTileColors = [
  (tile: ColorToken('greenTile'), letter: ColorToken('onGreenTile')),
  (tile: ColorToken('blueTile'), letter: ColorToken('onBlueTile')),
  (tile: ColorToken('violetTile'), letter: ColorToken('onVioletTile')),
  (tile: ColorToken('pinkTile'), letter: ColorToken('onPinkTile')),
  (tile: ColorToken('amberTile'), letter: ColorToken('onAmberTile')),
  (tile: ColorToken('tealTile'), letter: ColorToken('onTealTile')),
];

const $appNameText = TextStyleToken('appNameText');
const $headingText = TextStyleToken('headingText');
const $titleText = TextStyleToken('titleText');
const $bodyText = TextStyleToken('bodyText');
const $labelText = TextStyleToken('labelText');
const $smallText = TextStyleToken('smallText');

const $spaceSmall = SpaceToken('spaceSmall');
const $spaceMedium = SpaceToken('spaceMedium');
