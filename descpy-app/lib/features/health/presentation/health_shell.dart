import 'package:descpy_app/core/domain/health_report.dart';
import 'package:descpy_app/core/domain/sidecar_exception.dart';
import 'package:descpy_app/core/domain/sidecar_state.dart';
import 'package:descpy_app/core/health/health_providers.dart';
import 'package:descpy_app/core/sidecar/sidecar_provider.dart';
import 'package:descpy_app/core/ui/tokens.dart';
import 'package:descpy_app/features/health/presentation/health_banner.dart';
import 'package:descpy_app/features/health/presentation/health_status.dart';
import 'package:descpy_app/features/health/presentation/service_down_view.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mix/mix.dart';

/// The app frame: shows readiness above [slivers], or instead of it when the
/// service is down.
class HealthShell extends ConsumerWidget {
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
  Widget build(BuildContext context, WidgetRef ref) {
    final health = ref.watch(healthProvider);
    final isNarrow = MediaQuery.sizeOf(context).width < _narrowWidth;
    final padding = EdgeInsets.all(isNarrow ? 16 : 40);

    final (status, problem) = switch (ref.watch(sidecarProvider)) {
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
  static (HealthStatusKind?, Unhealthy?) _readiness(
    AsyncValue<HealthReport> health,
  ) {
    return switch (health) {
      // The sidecar was started again, which makes the last error outdated. A
      // check that the user asked for is an `AsyncError` until it has finished.
      AsyncLoading(hasError: true) => (HealthStatusKind.checking, null),
      // Errors come first: a failed check still carries the last good value.
      AsyncValue(error: SidecarUnreachableException()) => (null, null),
      AsyncValue(hasError: true) => (HealthStatusKind.issue, _unusableAnswer),
      AsyncValue(value: final Unhealthy report) => (
        HealthStatusKind.issue,
        report,
      ),
      AsyncValue(value: Healthy()) => (HealthStatusKind.ready, null),
      _ => (HealthStatusKind.checking, null),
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
