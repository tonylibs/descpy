import 'package:descpy_app/app.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

void main() {
  runApp(
    ProviderScope(
      // Show a failure at once; the user retries with the refresh button.
      retry: (_, _) => null,
      child: const DescpyApp(),
    ),
  );
}
