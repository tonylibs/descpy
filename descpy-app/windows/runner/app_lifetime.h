#ifndef RUNNER_APP_LIFETIME_H_
#define RUNNER_APP_LIFETIME_H_

// Makes Windows end every process that this app starts, and every process those
// start, when the app ends in any way. Call it before anything else can start a
// process. See docs/adr/0012-end-the-sidecar-with-the-app-through-a-job-object.md.
void EndChildProcessesWithApp();

// Returns true if this is the only running app of this user session. Otherwise
// it brings the window of the other app to the front and returns false.
bool ClaimSingleInstance(const wchar_t* window_title);

#endif  // RUNNER_APP_LIFETIME_H_
