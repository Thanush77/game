/* SPDX-License-Identifier: LGPL-2.1-or-later */
#ifndef PC_WINE_IOS_RENDER_GATE_H
#define PC_WINE_IOS_RENDER_GATE_H
#include <pthread.h>

/* Only rendering workers wait. UIKit can close the gate while holding the
 * same lock used for commit, so no later commit races past deactivation. */
typedef struct {
    pthread_mutex_t lock;
    pthread_cond_t changed;
    int enabled;
    int active;
} PCWineRenderGate;
#define PC_WINE_RENDER_GATE_INITIALIZER \
    { PTHREAD_MUTEX_INITIALIZER, PTHREAD_COND_INITIALIZER, 0, 1 }

static inline void pc_wine_render_gate_begin(PCWineRenderGate *gate)
{
    pthread_mutex_lock(&gate->lock);
    while (gate->enabled && !gate->active)
        pthread_cond_wait(&gate->changed, &gate->lock);
}
static inline void pc_wine_render_gate_end(PCWineRenderGate *gate)
{
    pthread_mutex_unlock(&gate->lock);
}
/* Returns with the lock held, letting the caller snapshot every command
 * buffer committed before the transition. It never waits for a worker. */
static inline void pc_wine_render_gate_pause(PCWineRenderGate *gate)
{
    pthread_mutex_lock(&gate->lock);
    if (gate->enabled) gate->active = 0;
}
static inline void pc_wine_render_gate_resume(PCWineRenderGate *gate)
{
    pthread_mutex_lock(&gate->lock);
    gate->active = 1;
    pthread_cond_broadcast(&gate->changed);
    pthread_mutex_unlock(&gate->lock);
}

/* Native Metal wrapper. No Objective-C or UIKit types cross the Wine ABI. */
void pc_wine_render_enable(int active);
void pc_wine_render_set_active(int active);
void pc_wine_render_wait_active(void);
void pc_wine_render_commit(void *command_buffer);
#endif
