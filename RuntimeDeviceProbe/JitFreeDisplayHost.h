// SPDX-License-Identifier: GPL-2.0-or-later
#ifndef PC_JIT_FREE_DISPLAY_HOST_H
#define PC_JIT_FREE_DISPLAY_HOST_H
#include <stdint.h>

typedef struct PCJitFreeDisplayHost PCJitFreeDisplayHost;

typedef struct {
    uint64_t owner_identity, window_identity;
    uint32_t width, height;
    uint32_t prepared, active, foreground, landscape, shim_registered;
    uint32_t present_observations, gpu_completions, gpu_errors;
    uint32_t observation_registration_failures, cancelled_uncommitted;
    uint32_t actual_presentations, missing_presentation_time;
    uint32_t pending_gpu, pending_display;
    double prepared_uptime, activated_uptime;
    double first_gpu_completion_uptime, first_presentation_uptime;
    double first_drawable_presentation_time;
} PCJitFreeDisplaySnapshot;

// Native, signed caller only: object addresses below MUST NEVER be copied into
// guest memory. The Metal bridge must publish its own opaque object identities.
// owner_identity is an unreused session/process identity, not a guest HWND.
// All UIKit mutations run on the main queue. Callers must keep that queue live;
// these synchronous operations are not substitutes for a launch supervisor.
// Prepare adds a hidden owned surface, without changing the existing Wine shim.
uint32_t pc_jf_display_host_prepare(uint64_t owner_identity, uint32_t width,
    uint32_t height, uint64_t native_device, PCJitFreeDisplayHost **output);

// The caller first validates that window_identity is a live HWND in the owning
// interpreter process and has the supplied client dimensions. One independent
// surface may own the original global display shim at a time. Native Wine must
// be inactive, and MADEIRA_DESKTOP must select its fullscreen singleton path.
// previous_native_layer is the trusted caller's previously registered layer,
// retained for restoration. NULL is valid only when no earlier layer was bound.
// There is no original shim getter: this ownership assertion cannot be inferred
// here. A second independent owner is rejected; no existing view is removed.
// Activation requires an active foreground scene with landscape host geometry.
uint32_t pc_jf_display_host_activate(PCJitFreeDisplayHost *, uint64_t owner_identity,
    uint64_t window_identity, uint32_t width, uint32_t height,
    uint64_t previous_native_layer);
uint32_t pc_jf_display_host_resize(PCJitFreeDisplayHost *, uint64_t owner_identity,
    uint64_t window_identity, uint32_t width, uint32_t height);

// Returns the live native layer to the reviewed provider, never to the guest.
// Suspended/inactive surfaces return STATUS_DEVICE_NOT_READY with output zero.
// The runtime must check this gate before calling a potentially blocking
// nextDrawable wrapper; this helper never creates or fabricates a drawable.
uint32_t pc_jf_display_host_native_layer(PCJitFreeDisplayHost *,
    uint64_t owner_identity, uint64_t window_identity, uint64_t *native_layer);

// Observes an actual native command buffer/drawable before commit. This does
// not encode, commit, present, read pixels, or manufacture frame evidence.
// Drawable ownership, device, layer and size are checked. GPU completion and
// CAMetalDrawable's real presentedTime are recorded separately. A presentation
// is not proof that its pixels contain the GTA loading screen; pixel inspection
// and original game identity remain separate qualification requirements.
uint32_t pc_jf_display_host_observe_present(PCJitFreeDisplayHost *,
    uint64_t owner_identity, uint64_t window_identity,
    uint64_t native_command_buffer, uint64_t native_drawable);
// The bridge calls this on a failed encode/present path only while the native
// command remains uncommitted. Committed GPU work cannot be cancelled here.
uint32_t pc_jf_display_host_cancel_uncommitted(PCJitFreeDisplayHost *,
    uint64_t owner_identity, uint64_t window_identity,
    uint64_t native_command_buffer);
uint32_t pc_jf_display_host_snapshot(PCJitFreeDisplayHost *,
    uint64_t owner_identity, PCJitFreeDisplaySnapshot *);

// Hide and restore the caller's prior shim layer. Keep the native surface alive
// while guest/native leases drain. Destroy rejects active/pending GPU work and
// must be called only after every bridge view/layer/drawable lease is released.
uint32_t pc_jf_display_host_deactivate(PCJitFreeDisplayHost *, uint64_t owner_identity);
uint32_t pc_jf_display_host_destroy(PCJitFreeDisplayHost **, uint64_t owner_identity);
#endif
