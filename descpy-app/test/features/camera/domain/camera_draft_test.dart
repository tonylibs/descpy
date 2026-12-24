import 'package:descpy_app/features/camera/domain/camera_draft.dart';
import 'package:descpy_app/features/camera/domain/camera_settings.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  const saved = CameraSettings();
  const edits = [
    (
      CameraDraft(facing: CameraFacing.front),
      CameraSettings(facing: CameraFacing.front),
    ),
    (
      CameraDraft(quality: CameraQuality.hd),
      CameraSettings(quality: CameraQuality.hd),
    ),
    (
      CameraDraft(rotation: CameraRotation.halfTurn),
      CameraSettings(rotation: CameraRotation.halfTurn),
    ),
    (CameraDraft(microphone: true), CameraSettings(microphone: true)),
  ];

  test('changes nothing while empty', () {
    expect(const CameraDraft().applyTo(saved), saved);
  });

  test('changes only what was edited', () {
    for (final (draft, expected) in edits) {
      expect(draft.applyTo(saved), expected);
    }
  });

  test('collects edits, of which the last one of a setting counts', () {
    final all = edits.map((edit) => edit.$1).fold(
      const CameraDraft(quality: CameraQuality.qhd),
      (draft, edit) {
        return draft.merge(edit);
      },
    );
    expect(
      all.applyTo(saved),
      const CameraSettings(
        facing: CameraFacing.front,
        quality: CameraQuality.hd,
        rotation: CameraRotation.halfTurn,
        microphone: true,
      ),
    );
  });
}
