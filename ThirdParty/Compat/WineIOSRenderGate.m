/* SPDX-License-Identifier: LGPL-2.1-or-later */
#import <Foundation/Foundation.h>
#import <Metal/Metal.h>
#include "WineIOSRenderGate.h"

static PCWineRenderGate g_gate = PC_WINE_RENDER_GATE_INITIALIZER;
/* One retained, latest committed buffer per queue. UIKit snapshots this
 * after closing the gate; older buffers on that queue precede this one. */
static NSMutableDictionary<NSValue *, id<MTLCommandBuffer>> *g_last_buffers;

void pc_wine_render_enable(int active)
{
    pthread_mutex_lock(&g_gate.lock);
    if (!g_last_buffers) g_last_buffers = [NSMutableDictionary new];
    g_gate.enabled = 1;
    g_gate.active = active != 0;
    if (g_gate.active) pthread_cond_broadcast(&g_gate.changed);
    pc_wine_render_gate_end(&g_gate);
}

void pc_wine_render_set_active(int active)
{
    if (active) {
        pc_wine_render_gate_resume(&g_gate);
        return;
    }
    pc_wine_render_gate_pause(&g_gate);
    NSArray<id<MTLCommandBuffer>> *buffers = [g_last_buffers.allValues copy];
    pc_wine_render_gate_end(&g_gate);
    /* Apple's lifecycle contract is scheduling, not waiting for the whole
     * GPU workload to finish. Nothing here waits for Wine or the main queue. */
    for (id<MTLCommandBuffer> buffer in buffers) {
        if (buffer.status < MTLCommandBufferStatusScheduled)
            [buffer waitUntilScheduled];
    }
    [buffers release];
}

void pc_wine_render_wait_active(void)
{
    pc_wine_render_gate_begin(&g_gate);
    pc_wine_render_gate_end(&g_gate);
}

void pc_wine_render_commit(void *command_buffer)
{
    id<MTLCommandBuffer> buffer = (id<MTLCommandBuffer>)command_buffer;
    pc_wine_render_gate_begin(&g_gate);
    [buffer commit];
    if (g_gate.enabled && buffer)
        g_last_buffers[[NSValue valueWithPointer:(void *)buffer.commandQueue]] = buffer;
    pc_wine_render_gate_end(&g_gate);
}
