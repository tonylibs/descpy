import 'package:descpy_app/features/mirror/open_mirror_button.dart';
import 'package:descpy_app/features/mirror/scrcpy_status_card.dart';
import 'package:material_ui/material_ui.dart';

class MirrorScreen extends StatelessWidget {
  const MirrorScreen({super.key});

  static const _contentWidth = 520.0;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(40),
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: _contentWidth),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text('descpy', style: Theme.of(context).textTheme.displaySmall),
              const SizedBox(height: 32),
              const ScrcpyStatusCard(),
              const SizedBox(height: 20),
              const OpenMirrorButton(),
            ],
          ),
        ),
      ),
    );
  }
}
