import 'package:descpy_app/core/presentation/bloc/health_bloc.dart';
import 'package:descpy_app/core/ui/app_button.dart';
import 'package:descpy_app/core/ui/button_styles.dart';
import 'package:descpy_app/core/ui/tokens.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:mix/mix.dart';

/// Sends [event], which has health checked again. Disabled while a check runs.
class RetryButton extends StatelessWidget {
  const RetryButton({
    super.key,
    this.foreground = $accent,
    this.event = const HealthCheckRequested(),
  });

  final ColorToken foreground;

  final HealthEvent event;

  @override
  Widget build(BuildContext context) {
    final isChecking = context.select(
      (HealthBloc bloc) => bloc.state.isChecking,
    );
    return AppButton(
      label: 'Retry',
      style: outlinedButtonStyle(foreground),
      onPressed: isChecking
          ? null
          : () => context.read<HealthBloc>().add(event),
    );
  }
}
