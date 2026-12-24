import 'package:descpy_app/core/domain/window_mode.dart';
import 'package:descpy_app/features/dex/domain/dex_draft.dart';
import 'package:descpy_app/features/dex/domain/dex_settings.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  const saved = DexSettings();
  const edits = [
    (
      DexDraft(resolution: DexResolution.hd),
      DexSettings(resolution: DexResolution.hd),
    ),
    (
      DexDraft(onClose: DexOnClose.close),
      DexSettings(onClose: DexOnClose.close),
    ),
    (DexDraft(audio: false), DexSettings(audio: false)),
    (
      DexDraft(windowMode: WindowMode.fullscreen),
      DexSettings(windowMode: WindowMode.fullscreen),
    ),
  ];

  test('changes nothing while empty', () {
    expect(const DexDraft().applyTo(saved), saved);
  });

  test('changes only what was edited', () {
    for (final (draft, expected) in edits) {
      expect(draft.applyTo(saved), expected);
    }
  });

  test('collects edits, of which the last one of a setting counts', () {
    final all = edits.map((edit) => edit.$1).fold(
      const DexDraft(resolution: DexResolution.qhd),
      (draft, edit) {
        return draft.merge(edit);
      },
    );
    expect(
      all.applyTo(saved),
      const DexSettings(
        resolution: DexResolution.hd,
        onClose: DexOnClose.close,
        audio: false,
        windowMode: WindowMode.fullscreen,
      ),
    );
  });
}
