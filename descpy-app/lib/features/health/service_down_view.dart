import 'package:descpy_app/features/health/retry_button.dart';
import 'package:material_ui/material_ui.dart';

class ServiceDownView extends StatelessWidget {
  const ServiceDownView({super.key});

  @override
  Widget build(BuildContext context) {
    return Column(
      mainAxisAlignment: MainAxisAlignment.center,
      children: [
        Semantics(
          liveRegion: true,
          child: Text(
            "descpy service isn't running",
            textAlign: TextAlign.center,
            style: Theme.of(context).textTheme.titleLarge,
          ),
        ),
        const SizedBox(height: 20),
        const RetryButton(),
      ],
    );
  }
}
