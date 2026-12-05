#ifndef PC_EXECUTION_PROBE_H
#define PC_EXECUTION_PROBE_H
#include <stdint.h>
#include "TelegramClientBridge.h"
#ifdef PC_JSNOW_NATIVE_MAIN
#include "../jsnow/Runtime/NativeSessionControl.h"
#include "JitFreeMetalSurfaceProvider.h"
#endif
#ifdef PC_WEBKIT_GAME_MAIN
#include "../Tests/WebKitX64ClockImports.h"
#include "JitFreeMetalSurfaceProvider.h"
#include "PCGamesCloudEngine.h"
#endif
#ifdef PC_INDEPENDENT_WINDOWS_MAIN_APP
#include "PCIndependentWindows.h"
#endif
#ifdef PC_TCI_PROBE
#include "InterpreterProbe.h"
#endif
#ifdef PC_JIT_FREE_BRIDGE
#include "JitFreeWineBridge.h"
#include "JitFreeProcessLifecycle.h"
#include "JitFreeSession.h"
#include "JitFreeMetalBridge.h"
#endif
#ifdef PC_WINE_PROBE
#include "WineProbe.h"
#include "Winios/Winios.h"
#endif

// The observer persists each stage before a potentially fatal operation.
// Return zero to stop when evidence cannot be saved.
typedef int (*PCProbeObserver)(void *context, const char *stage, int error_number, int value);
int pc_probe_run(PCProbeObserver observer, void *context);
// Allocation permission only: never writes or executes generated instructions.
int pc_probe_jit_allocation(PCProbeObserver observer, void *context);
// Set only by our development debugger. The debugger owns the RX allocation.
extern volatile uintptr_t pc_probe_debugger_rx_address;
extern volatile int pc_probe_debugger_rx_ready;
extern volatile uintptr_t pc_probe_debugger_rx_bytes;
int pc_probe_debugger_alias(PCProbeObserver observer, void *context);
// Original full-pool test: execute/rewrite at both ends of every page after
// debugger detach. Used to qualify sparse priming before changing game startup.
extern volatile int pc_probe_pool_check_requested;
int pc_probe_debugger_pool_check(PCProbeObserver observer, void *context);
#ifdef PC_FEX_PROBE
int pc_probe_fex(PCProbeObserver observer, void *context);
// Requires a debugger-prepared pool, but refuses to translate while attached.
// The app owns and releases the pool after the debugger hands it over.
int pc_probe_fex_detached(PCProbeObserver observer, void *context);
#endif
int pc_probe_debugger_attached(void); // -1 means unavailable, not detached
const char *pc_probe_architecture(void);
const char *pc_probe_hardware(void);

#endif
