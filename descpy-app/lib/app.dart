import 'package:descpy_app/core/api/device.dart';
import 'package:descpy_app/core/ui/app_theme.dart';
import 'package:descpy_app/features/devices/devices_section.dart';
import 'package:descpy_app/features/health/health_shell.dart';
import 'package:descpy_app/features/mirror/mirror_button.dart';
import 'package:material_ui/material_ui.dart';

class DescpyApp extends StatelessWidget {
  const DescpyApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'descpy',
      debugShowCheckedModeBanner: false,
      theme: AppTheme.materialTheme(Brightness.light),
      darkTheme: AppTheme.materialTheme(Brightness.dark),
      // Above the Navigator, so that dialogs and menus get the tokens too.
      builder: (context, navigator) => AppTheme(child: navigator!),
      home: const HealthShell(
        child: DevicesSection(actionBuilder: _mirrorButton),
      ),
    );
  }

  // Joined here, because features must not import each other.
  static Widget _mirrorButton(Device device) => MirrorButton(device.serial);
}
