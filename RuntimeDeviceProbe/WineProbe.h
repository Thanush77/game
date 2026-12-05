#ifndef PC_WINE_PROBE_H
#define PC_WINE_PROBE_H
#include <stdint.h>

// Default pool size; --wine-pool-mib=256|512 selects a larger one.
#define PC_WINE_PROBE_POOL_BYTES (128u * 1024u * 1024u)

// The pool size this launch expects. The LLDB helper refuses to allocate a
// different size.
extern volatile uint64_t pc_wine_probe_requested_pool_bytes;

// Set once the app has shaped its free address space for the debugger's
// first-fit RX allocation. The LLDB helper refuses to allocate before this.
extern volatile int pc_wine_probe_placement_ready;

// Reserves nothing new; plugs low holes and releases the placeholder reserved
// at image load. Returns 0 when the placeholder was held, 1 when placement is
// left to chance (recorded in the report).
int pc_wine_probe_prepare_placement(void);
// Cancelling is safe only before the placeholder handoff or Wine starts.
int pc_wine_probe_can_cancel(void);
int pc_wine_probe_cancel_preparation(void);
// Current-process addresses and nonce for our controlled on-device helper.
// NULL until placement is ready; never substitutes attach-only for readiness.
const char *pc_wine_probe_helper_context(void);
extern volatile int pc_wine_probe_helper_failed;
// Legacy debugger call; new preparation uses the app-side stop handshake.
int pc_wine_probe_release_placeholder(void);
extern volatile int pc_wine_probe_debugger_release_requested;
extern volatile int pc_wine_probe_debugger_release_completed;
extern volatile int pc_wine_probe_debugger_release_result;
// Poll only before starting Wine. A request releases the placeholder, then
// sends this process SIGSTOP for debugger allocation and pool publication.
int pc_wine_probe_debugger_release_if_requested(void);
// Runs `executable` from `game_folder` (mapped as drive D:) instead of a
// bundled fixture, with no timeout. Call before placement. Returns 0 on success.
int pc_wine_probe_configure_game(const char *game_folder, const char *executable);
// Puts a full-width CAMetalLayer on the app window and registers it with
// DXMT's display shim. For games, attach after pool handover so preparation
// never covers the library. The allocated pool protects its own address range.
void pc_wine_probe_attach_display(void);
// Hide/show without releasing the Metal layer borrowed by the runtime.
void pc_wine_probe_set_display_visible(int visible);
// Present attempts from the real DXMT path, not Wine desktop GDI painting.
int pc_wine_probe_has_presented(void);
void pc_wine_probe_hide_startup_keys(void);
// Starts the run on a background thread once the debugger has handed over
// the pool and detached. Returns 0 if the run thread started.
int pc_wine_probe_start(void);
// 0 = not started, 1 = running, 2 = finished (inspect the report).
int pc_wine_probe_state(void);
const char *pc_wine_probe_summary(void);

#endif
