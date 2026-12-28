part of 'apps_bloc.dart';

sealed class AppsEvent {
  const AppsEvent();
}

/// The user sees Apps from now on.
class AppsOpened extends AppsEvent {
  const AppsOpened();
}

/// The user left Apps. Only the last list of each device is kept.
class AppsClosed extends AppsEvent {
  const AppsClosed();
}

/// Loads the apps of the shown device, if that is possible.
class AppsRefreshRequested extends AppsEvent {
  const AppsRefreshRequested();
}

/// Opens [app] with [template] on the shown device, unless it is opening already.
class AppOpenRequested extends AppsEvent {
  const AppOpenRequested(this.app, this.template);

  final DeviceApp app;
  final AppTemplate template;
}

/// The tile of [app] is about to be visible.
class AppIconRequested extends AppsEvent {
  const AppIconRequested(this.app);

  final DeviceApp app;
}
