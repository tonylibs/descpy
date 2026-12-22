#include "app_lifetime.h"

#include <windows.h>

namespace {

// `Local\` limits the name to the session of this user.
constexpr const wchar_t kInstanceMutexName[] = L"Local\\descpy_app";

// Must match `kWindowClassName` in win32_window.cpp.
constexpr const wchar_t kWindowClassName[] = L"FLUTTER_RUNNER_WIN32_WINDOW";

}  // namespace

void EndChildProcessesWithApp() {
  HANDLE job = ::CreateJobObjectW(nullptr, nullptr);
  if (job == nullptr) {
    ::OutputDebugStringW(L"descpy: could not create the job object\n");
    return;
  }

  JOBOBJECT_EXTENDED_LIMIT_INFORMATION limits = {};
  limits.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;
  if (!::SetInformationJobObject(job, JobObjectExtendedLimitInformation,
                                 &limits, sizeof(limits)) ||
      !::AssignProcessToJobObject(job, ::GetCurrentProcess())) {
    ::OutputDebugStringW(L"descpy: could not set up the job object\n");
    ::CloseHandle(job);
    return;
  }

  // The handle stays open on purpose. Windows closes it when this process ends,
  // and closing the last handle ends every process in the job.
}

bool ClaimSingleInstance(const wchar_t* window_title) {
  // The handle stays open on purpose, so that the name exists until the app ends.
  HANDLE mutex = ::CreateMutexW(nullptr, FALSE, kInstanceMutexName);
  if (mutex == nullptr || ::GetLastError() != ERROR_ALREADY_EXISTS) {
    return true;
  }

  // There is no window yet if the other app has only just been opened. It will
  // come to the front by itself.
  HWND window = ::FindWindowW(kWindowClassName, window_title);
  if (window != nullptr) {
    if (::IsIconic(window)) {
      ::ShowWindow(window, SW_RESTORE);
    }
    ::SetForegroundWindow(window);
  }
  ::CloseHandle(mutex);
  return false;
}
