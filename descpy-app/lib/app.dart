import 'package:descpy_app/features/health/health_shell.dart';
import 'package:descpy_app/features/mirror/mirror_screen.dart';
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
      home: const HealthShell(child: MirrorScreen()),
    );
  }

  ThemeData _theme(Brightness brightness) {
    return ThemeData(
      colorScheme: ColorScheme.fromSeed(
        seedColor: _seedColor,
        brightness: brightness,
      ),
    );
  }
}
