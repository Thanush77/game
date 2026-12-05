#ifndef HALLOW_ANDROID_LINUX_PROCESS_H
#define HALLOW_ANDROID_LINUX_PROCESS_H
// Experimental read-only Linux process environment; not a complete Android OS.
int pc_android_linux_process(const char *root, const char *program,
                             const char *argument, const char *report_path);
int pc_android_linux_process_argv(const char *root, const char *program,
                                 unsigned argument_count, const char *const *arguments,
                                 const char *report_path);
int pc_android_linux_debugger_state(void);
#endif
