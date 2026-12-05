// SPDX-License-Identifier: GPL-3.0-or-later
// JSNOW bridge: what the rules side reports each frame. Shared by the Mac recorder and the iPhone app.
#ifndef JSNOW_BRIDGE_HOST_H
#define JSNOW_BRIDGE_HOST_H
typedef struct { float origin[3], angles[3]; int frame, skin, effects; char model[64]; float light; } JNBridgeEntity;
typedef struct {
    double time; float vieworg[3], viewangles[3], punch[3]; int stats[32];
    int weapon_frame; char weapon_model[64]; int tints[4][4]; int light_count; float lights[32][5]; int entity_count;
    float weapon_origin[3], weapon_angles[3], weapon_light;      /* the gun: where the engine put it and the light level at that spot */
} JNBridgeView;
int jn_bridge_view(JNBridgeView *out);                       /* call after every engine step */
int jn_bridge_entities(JNBridgeEntity *out, int capacity);
/* The player's look direction belongs to the display side, which changes it at display rate: set it before a step and
 * read it back after (the engine may turn the player itself: teleporters, level starts). */
void jn_bridge_set_angles(float pitch, float yaw);
void jn_bridge_get_angles(float out[3]);
static inline float jn_view_light(const JNBridgeView *v, int i, int k) { return v->lights[i][k]; }
static inline int jn_view_tint(const JNBridgeView *v, int i, int k) { return v->tints[i][k]; }
#endif
