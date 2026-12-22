import 'dart:convert';
import 'dart:io';

/// The sidecar's output and the app's notes about it, in `sidecar.log`.
///
/// The log of the run before is kept as `sidecar.previous.log`. The log only
/// helps to find problems, so failing to write it never causes one.
class SidecarLog {
  SidecarLog._(this._file);

  /// Starts a new log in [folder]. Without a usable folder, nothing is kept.
  factory SidecarLog.open(String? folder) {
    if (folder == null) return SidecarLog._(null);
    final path = '$folder${Platform.pathSeparator}sidecar';
    final file = File('$path.log');
    try {
      Directory(folder).createSync(recursive: true);
      _keepAsPrevious(file, '$path.previous.log');
      // Appends, in case the old log could not be moved away.
      return SidecarLog._(file.openSync(mode: FileMode.append));
    } on FileSystemException {
      return SidecarLog._(null);
    }
  }

  static void _keepAsPrevious(File file, String path) {
    try {
      if (file.existsSync()) file.renameSync(path);
    } on FileSystemException {
      // Another program, such as an editor, has one of the files open.
    }
  }

  RandomAccessFile? _file;

  void add(List<int> output) {
    try {
      _file?.writeFromSync(output);
    } on FileSystemException {
      close();
    }
  }

  void note(String text) =>
      add(utf8.encode('${DateTime.now().toIso8601String()} descpy: $text\n'));

  void close() {
    final file = _file;
    _file = null;
    try {
      file?.closeSync();
    } on FileSystemException {
      // The disk may be full or gone. There is nothing left to do.
    }
  }
}
