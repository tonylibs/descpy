import 'package:flutter_bloc/flutter_bloc.dart';

/// The built-in modes of descpy.
enum AppMode {
  mirror('Mirror', 'Show and control a screen of your phone.'),
  dex('Dex', 'Use your phone as a desktop, on a new screen.'),
  camera('Camera', 'Show what the camera of your phone sees.'),
  apps('Apps', 'Open apps of your phone, each in its own window.'),
  audio('Audio', "Play your phone's sound on this PC.");

  const AppMode(this.title, this.description);

  final String title;
  final String description;
}

/// The mode that the page shows.
class AppModeCubit extends Cubit<AppMode> {
  AppModeCubit() : super(AppMode.mirror);

  void select(AppMode mode) => emit(mode);
}
