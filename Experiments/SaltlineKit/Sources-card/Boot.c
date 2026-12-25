// SaltlineKit is loaded by HALLOW (weak load command). This runs once when the framework loads, before HALLOW's main();
// it only schedules the launcher, which waits for HALLOW's window scene to become active.
extern void saltline_start(void);
__attribute__((constructor)) static void saltline_boot(void) { saltline_start(); }
