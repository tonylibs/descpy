import 'package:descpy_app/core/api/device.dart';
import 'package:descpy_app/features/devices/devices_section.dart';
import 'package:descpy_app/features/health/health_shell.dart';
import 'package:descpy_app/features/mirror/mirror_button.dart';
import 'package:material_ui/material_ui.dart';

class DescpyApp extends StatelessWidget {
  const DescpyApp({super.key});

  static const _seedColor = Color(0xFF1F7A5C);

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'descpy',
      debugShowCheckedModeBanner: false,
      theme: _theme(Brightness.light),
      darkTheme: _theme(Brightness.dark),
      home: const HealthShell(
        child: DevicesSection(actionBuilder: _mirrorButton),
      ),
    );
  }

  // Joined here, because features must not import each other.
  static Widget _mirrorButton(Device device) => MirrorButton(device.serial);

  ThemeData _theme(Brightness brightness) {
    return ThemeData(
      colorScheme: ColorScheme.fromSeed(
        seedColor: _seedColor,
        brightness: brightness,
      ),
    );
  }
}
