// SPDX-License-Identifier: GPL-3.0-or-later
// JSNOW bridge export: reads what the open engine already knows each frame (true view, weapon, moving things,
// lights, screen tints). Built together with jsnow/Phase0/TitleHost.c into a SEPARATE library; the existing
// host library and its source are not changed.
#include "quakedef.h"
#include "client.h"
#include "render.h"
#include "model.h"
#include <string.h>
#include <stdio.h>

#include "bridge_host.h"
extern int R_LightPoint(vec3_t p);          /* the engine's own "how bright is it here" */

int jn_bridge_view(JNBridgeView *o) {
    if (!o) return -1;
    memset(o, 0, sizeof *o); o->time = cl.time;
    for (int i = 0; i < 3; i++) { o->vieworg[i] = r_refdef.vieworg[i]; o->viewangles[i] = r_refdef.viewangles[i]; o->punch[i] = cl.punchangle[i]; }
    for (int i = 0; i < 32 && i < MAX_CL_STATS; i++) o->stats[i] = cl.stats[i];
    o->weapon_frame = cl.viewent.frame;
    if (cl.viewent.model) snprintf(o->weapon_model, sizeof o->weapon_model, "%s", cl.viewent.model->name);
    for (int i = 0; i < 4 && i < NUM_CSHIFTS; i++) { for (int c = 0; c < 3; c++) o->tints[i][c] = cl.cshifts[i].destcolor[c]; o->tints[i][3] = cl.cshifts[i].percent; }
    /* Call after EVERY engine step. A light lit the frame just drawn if it is still alive, or if this step's decay
     * (which runs after drawing) is what expired it: its countdown changed since the previous call. */
    static float last_die[MAX_DLIGHTS];
    for (int i = 0; i < MAX_DLIGHTS; i++) {
        int lit = cl_dlights[i].radius > 0 && (cl_dlights[i].die > 0 || cl_dlights[i].die != last_die[i]);
        last_die[i] = cl_dlights[i].die;
        if (lit && o->light_count < 32) {
            float *l = o->lights[o->light_count++];
            l[0] = cl_dlights[i].origin[0]; l[1] = cl_dlights[i].origin[1]; l[2] = cl_dlights[i].origin[2]; l[3] = cl_dlights[i].radius; l[4] = cl_dlights[i].minlight;
        }
    }
    for (int i = 0; i < 3; i++) { o->weapon_origin[i] = cl.viewent.origin[i]; o->weapon_angles[i] = cl.viewent.angles[i]; }
    if (cl.worldmodel && cl.viewent.model) { vec3_t p; VectorCopy(cl.viewent.origin, p); o->weapon_light = (float)R_LightPoint(p); }
    o->entity_count = cl_numvisedicts; return 0;
}

int jn_bridge_entities(JNBridgeEntity *o, int capacity) {
    int n = 0;
    for (int i = 0; i < cl_numvisedicts && n < capacity; i++) {
        const entity_t *e = &cl_visedicts[i];
        if (!e->model) continue;
        JNBridgeEntity *d = &o[n++]; memset(d, 0, sizeof *d);
        for (int k = 0; k < 3; k++) { d->origin[k] = e->origin[k]; d->angles[k] = e->angles[k]; }
        d->frame = e->frame; d->skin = e->skinnum; d->effects = e->effects; snprintf(d->model, sizeof d->model, "%s", e->model->name);
        if (cl.worldmodel) { vec3_t p; VectorCopy(e->origin, p); d->light = (float)R_LightPoint(p); }
    }
    return n;
}

void jn_bridge_set_angles(float pitch, float yaw) {
    if (pitch > 80) pitch = 80;
    if (pitch < -70) pitch = -70;                     /* the engine's own limits */
    cl.viewangles[PITCH] = pitch; cl.viewangles[YAW] = yaw;
}

void jn_bridge_get_angles(float out[3]) { for (int i = 0; i < 3; i++) out[i] = cl.viewangles[i]; }
