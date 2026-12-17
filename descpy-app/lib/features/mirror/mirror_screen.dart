import 'package:descpy_app/features/mirror/open_mirror_button.dart';
import 'package:material_ui/material_ui.dart';

/// Page content; the app frame around it shows whether mirroring is possible.
class MirrorScreen extends StatelessWidget {
  const MirrorScreen({super.key});

  @override
  Widget build(BuildContext context) => const OpenMirrorButton();
}
