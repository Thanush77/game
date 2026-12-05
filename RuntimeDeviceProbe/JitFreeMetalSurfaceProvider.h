// SPDX-License-Identifier: GPL-2.0-or-later
#pragma once
#include "JitFreeMetalBridge.h"
// Main-thread only. Returns an owned UIView; caller takes the +1.
void *pc_jf_metal_surface_host_create(void);
uint64_t pc_jf_metal_surface_presented_count(void);
// Actual compositor timestamp intervals, not encode/commit timing. Buckets
// are 1-ms upper bounds; bin 255 includes every interval above 254 ms. This
// measures displayed cadence only; it does not identify gameplay content.
#define PC_JF_SURFACE_INTERVAL_BINS 256U
typedef struct {
    uint64_t generation, frames, intervals, out_of_order;
    double first_presented_seconds, last_presented_seconds;
    double interval_sum_seconds, maximum_interval_seconds;
    uint64_t interval_bins[PC_JF_SURFACE_INTERVAL_BINS];
} PCJitFreeSurfaceTiming;
int pc_jf_metal_surface_timing(PCJitFreeSurfaceTiming *);
PCJitFreeMetalSurfaceProvider pc_jf_metal_ios_surface_provider(void);
PCJitFreeMetalPresentationProvider pc_jf_metal_ios_presentation_provider(void);
