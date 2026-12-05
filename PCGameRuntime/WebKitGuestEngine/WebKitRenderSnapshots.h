/* SPDX-License-Identifier: GPL-2.0-or-later */
#ifndef PC_WEBKIT_RENDER_SNAPSHOTS_H
#define PC_WEBKIT_RENDER_SNAPSHOTS_H
#include <stddef.h>
#include <stdint.h>

enum { PC_WK_RENDER_MAX_NODES = 1024, PC_WK_RENDER_MAX_INPUTS = 2 * PC_WK_RENDER_MAX_NODES + 1,
       PC_WK_RENDER_MAX_BYTES = 1024 * 1024 };
typedef struct {
    uint64_t address;
    size_t bytes;
    const void *data;
} PCWKRenderInput;

/* Validate the complete copied input closure, independently of the JS plan.
 * Resource handles remain opaque; the common Metal bridge resolves them.
 * No native call, allocation, guest access or state change occurs here. */
int pc_wk_render_snapshots_validate(uint64_t arguments,
    const PCWKRenderInput *input, size_t count);
int pc_wk_blit_snapshots_validate(uint64_t arguments,
    const PCWKRenderInput *input, size_t count);
#endif
