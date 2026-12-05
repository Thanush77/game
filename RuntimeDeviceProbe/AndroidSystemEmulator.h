#ifndef HALLOW_ANDROID_SYSTEM_EMULATOR_H
#define HALLOW_ANDROID_SYSTEM_EMULATOR_H
#include <stddef.h>
// Isolated full-system experiment. One VM per native process; not HALLOW Play.
int pc_android_system_run(const char *framework, unsigned argc,
                          const char *const *argv, const char *console_path);
int pc_android_system_debugger_state(void);
// Local Unix-domain QMP only; no network service or external helper.
int pc_android_system_request_stop(const char *socket_path);
// Read-only guest CPU/run-state observation written to the diagnostic console.
int pc_android_system_observe(const char *socket_path);
// A single documented QMP request to this diagnostic's local owned VM.
// The caller supplies JSON and receives the actual reply (including errors).
int pc_android_system_qmp(const char *socket_path, const char *command,
                          char *reply, size_t capacity);
// Load the normally signed bundled ANGLE libraries used by QEMU's SPICE GL.
int pc_android_system_prepare_graphics(const char *framework_directory);
#endif
