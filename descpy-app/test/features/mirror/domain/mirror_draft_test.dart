import 'package:descpy_app/core/domain/window_mode.dart';
import 'package:descpy_app/features/mirror/domain/device_display.dart';
import 'package:descpy_app/features/mirror/domain/mirror_draft.dart';
import 'package:descpy_app/features/mirror/domain/mirror_settings.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  const saved = MirrorSettings();
  const edits = [
    (MirrorDraft(displayId: 2), MirrorSettings(displayId: 2)),
    (
      MirrorDraft(quality: MirrorQuality.low),
      MirrorSettings(quality: MirrorQuality.low),
    ),
    (MirrorDraft(audio: false), MirrorSettings(audio: false)),
    (
      MirrorDraft(phoneScreen: PhoneScreen.off),
      MirrorSettings(phoneScreen: PhoneScreen.off),
    ),
    (
      MirrorDraft(windowMode: WindowMode.fullscreen),
      MirrorSettings(windowMode: WindowMode.fullscreen),
    ),
  ];

  test('changes nothing while empty', () {
    expect(const MirrorDraft().applyTo(saved), saved);
  });

  test('changes only what was edited', () {
    for (final (draft, expected) in edits) {
      expect(draft.applyTo(saved), expected);
    }
  });

  test('collects edits, of which the last one of a setting counts', () {
    final all = edits.map((edit) => edit.$1).fold(
      const MirrorDraft(quality: MirrorQuality.best),
      (draft, edit) {
        return draft.merge(edit);
      },
    );
    expect(
      all.applyTo(saved),
      const MirrorSettings(
        displayId: 2,
        quality: MirrorQuality.low,
        audio: false,
        phoneScreen: PhoneScreen.off,
        windowMode: WindowMode.fullscreen,
      ),
    );
  });

  test('uses the main screen in place of one that is not there', () {
    const settings = MirrorSettings(displayId: 2, audio: false);
    expect(settings.onOneOf(const [DeviceDisplay(id: 2)]), settings);
    expect(
      settings.onOneOf(const [DeviceDisplay.main]),
      const MirrorSettings(audio: false),
    );
  });
}
