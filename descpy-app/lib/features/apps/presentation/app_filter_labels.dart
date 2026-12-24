import 'package:descpy_app/features/apps/domain/app_filter.dart';

extension AppFilterLabels on AppFilter {
  String get label => switch (this) {
    AppFilter.user => 'User',
    AppFilter.system => 'System',
    AppFilter.all => 'All',
  };

  /// Names the shown apps, before their number.
  String get title => switch (this) {
    AppFilter.user => 'User apps',
    AppFilter.system => 'System apps',
    AppFilter.all => 'All apps',
  };

  /// Names what is missing when there are none.
  String get noun => switch (this) {
    AppFilter.user => 'user apps',
    AppFilter.system => 'system apps',
    AppFilter.all => 'apps',
  };
}
