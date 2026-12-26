import 'package:descpy_app/features/apps/domain/app_template.dart';
import 'package:descpy_app/features/apps/presentation/template_labels.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  for (final (settings, summary) in const [
    (TemplateSettings(), 'Phone size · Audio on · Best quality'),
    (
      TemplateSettings(
        startingSize: StartingSize.quadHd,
        audio: false,
        quality: TemplateQuality.low,
      ),
      '1440p size · Audio off · Low bandwidth',
    ),
    (
      TemplateSettings(
        startingSize: StartingSize.tablet,
        quality: TemplateQuality.balanced,
      ),
      'Tablet size · Audio on · Balanced quality',
    ),
  ]) {
    test('sums up "$summary"', () => expect(settings.summary, summary));
  }
}
