import 'package:descpy_app/core/domain/health_report.dart';
import 'package:descpy_app/core/domain/health_state.dart';
import 'package:descpy_app/core/domain/sidecar_exception.dart';
import 'package:descpy_app/core/domain/sidecar_state.dart';
import 'package:descpy_app/core/presentation/bloc/health_bloc.dart';
import 'package:descpy_app/core/ui/tokens.dart';
import 'package:descpy_app/features/health/presentation/health_banner.dart';
import 'package:descpy_app/features/health/presentation/health_status.dart';
import 'package:descpy_app/features/health/presentation/service_down_view.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mix/mix.dart';

/// The app frame: shows readiness above [slivers], or instead of it when the
/// service is down.
class HealthShell extends StatelessWidget {
  const HealthShell({required this.slivers, super.key});

  static const _narrowWidth = 480.0;

  // Shown for an error or malformed answer, whose own text is too technical.
  static const _unusableAnswer = Unhealthy(
    reason: "descpy couldn't check its setup.",
    hint: "Try again. If that doesn't help, restart descpy.",
  );

  /// The page. Slivers, so that a long list builds only what is visible.
  final List<Widget> slivers;

  @override
  Widget build(BuildContext context) {
    final health = context.watch<HealthBloc>().state;
    final isNarrow = MediaQuery.sizeOf(context).width < _narrowWidth;
    final padding = EdgeInsets.all(isNarrow ? 16 : 40);

    final (status, problem) = switch (health.sidecar) {
      SidecarStarting() => (HealthStatusKind.starting, null),
      SidecarRestarting() => (
        HealthStatusKind.reconnecting,
        _readiness(health).$2,
      ),
      SidecarRunning() || SidecarFailed() => _readiness(health),
    };

    return Scaffold(
      body: CustomScrollView(
        slivers: [
          SliverPadding(
            padding: padding.copyWith(bottom: 0),
            sliver: SliverToBoxAdapter(child: _header(status)),
          ),
          SliverPadding(
            padding: padding.copyWith(top: 32),
            sliver: status == null
                ? const SliverFillRemaining(
                    hasScrollBody: false,
                    child: ServiceDownView(),
                  )
                : _page(problem),
          ),
        ],
      ),
    );
  }

  /// The status, or null if the service is down, and the problem to explain.
  static (HealthStatusKind?, Unhealthy?) _readiness(HealthState health) {
    return switch (health) {
      HealthState(error: SidecarUnreachableException()) => (null, null),
      HealthState(error: _?) => (HealthStatusKind.issue, _unusableAnswer),
      HealthState(report: final Unhealthy report) => (
        HealthStatusKind.issue,
        report,
      ),
      HealthState(report: Healthy()) => (HealthStatusKind.ready, null),
      HealthState(report: null) => (HealthStatusKind.checking, null),
    };
  }

  Widget _header(HealthStatusKind? status) {
    return Wrap(
      alignment: WrapAlignment.spaceBetween,
      crossAxisAlignment: WrapCrossAlignment.center,
      spacing: 16,
      children: [
        StyledText('descpy', style: TextStyler().style($appNameText.mix())),
        if (status != null) HealthStatus(status),
      ],
    );
  }

  Widget _page(Unhealthy? problem) {
    return SliverMainAxisGroup(
      slivers: [
        if (problem != null)
          SliverPadding(
            padding: const EdgeInsets.only(bottom: 24),
            sliver: SliverToBoxAdapter(child: HealthBanner(problem)),
          ),
        ...slivers,
      ],
    );
  }
}
