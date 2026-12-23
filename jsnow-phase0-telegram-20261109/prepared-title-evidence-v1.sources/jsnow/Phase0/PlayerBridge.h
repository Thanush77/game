// SPDX-License-Identifier: GPL-3.0-or-later
#ifndef JSNOW_PHASE0_PLAYER_BRIDGE_H
#define JSNOW_PHASE0_PLAYER_BRIDGE_H
#include "TitleHost.h"
typedef struct {
    double sample_rate, game_rate, aspect_ratio;
    uint64_t native_statements, verified_program_loads, resident_bytes;
} JNPhase0Info;
JNPhase0Info jn_phase0_info(void);
double jn_phase0_cpu_seconds(void);
void jn_phase0_pixel_digest(const uint16_t *, size_t pixels, uint8_t digest[32]);

typedef struct JNPhase0Audio JNPhase0Audio;
typedef struct { uint64_t written, read, underrun, dropped; uint32_t queued; } JNPhase0AudioStats;
// One serialized producer, one real-time audio consumer. The instance lives
// until process exit so an asynchronous render callback cannot outlive it.
JNPhase0Audio *jn_phase0_audio_create(void);
size_t jn_phase0_audio_push(JNPhase0Audio *, const int16_t *, size_t frames);
void jn_phase0_audio_render(JNPhase0Audio *, float *left, float *right, size_t frames);
void jn_phase0_audio_pause(JNPhase0Audio *, int paused);
JNPhase0AudioStats jn_phase0_audio_stats(JNPhase0Audio *);
#endif
