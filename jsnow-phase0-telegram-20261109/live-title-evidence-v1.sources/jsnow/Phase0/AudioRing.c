// SPDX-License-Identifier: GPL-3.0-or-later
#include "PlayerBridge.h"
#include <stdatomic.h>
#include <stdlib.h>
#define CAPACITY 8192u
struct JNPhase0Audio {
    int16_t samples[CAPACITY*2];
    _Atomic uint64_t write_index,read_index,written,read,underrun,dropped;
    _Atomic int paused,flush;
};
JNPhase0Audio *jn_phase0_audio_create(void) { return calloc(1,sizeof(JNPhase0Audio)); }
size_t jn_phase0_audio_push(JNPhase0Audio *ring,const int16_t *data,size_t frames) {
    if (!ring || !data || !frames || frames>CAPACITY) return 0;
    if (atomic_load_explicit(&ring->paused,memory_order_acquire)) return 0;
    uint64_t write=atomic_load_explicit(&ring->write_index,memory_order_relaxed);
    uint64_t read=atomic_load_explicit(&ring->read_index,memory_order_acquire);
    if (write-read>CAPACITY || frames>CAPACITY-(write-read)) {
        atomic_fetch_add_explicit(&ring->dropped,frames,memory_order_relaxed); return 0;
    }
    for (size_t i=0;i<frames;i++) {
        size_t slot=(size_t)((write+i)&(CAPACITY-1))*2;
        ring->samples[slot]=data[i*2]; ring->samples[slot+1]=data[i*2+1];
    }
    atomic_store_explicit(&ring->write_index,write+frames,memory_order_release);
    atomic_fetch_add_explicit(&ring->written,frames,memory_order_relaxed); return frames;
}
void jn_phase0_audio_render(JNPhase0Audio *ring,float *left,float *right,size_t frames) {
    if (!ring || !left || !right) return;
    uint64_t read=atomic_load_explicit(&ring->read_index,memory_order_relaxed);
    uint64_t write=atomic_load_explicit(&ring->write_index,memory_order_acquire);
    int paused=atomic_load_explicit(&ring->paused,memory_order_acquire);
    if (atomic_exchange_explicit(&ring->flush,0,memory_order_acq_rel)) read=write;
    size_t available=write-read<=CAPACITY ? (size_t)(write-read) : 0;
    size_t consume=paused ? 0 : (frames<available ? frames : available);
    for (size_t i=0;i<frames;i++) {
        size_t slot=(size_t)((read+i)&(CAPACITY-1))*2;
        left[i]=i<consume ? ring->samples[slot]/32768.0f : 0;
        right[i]=i<consume ? ring->samples[slot+1]/32768.0f : 0;
    }
    // Only the consumer mutates read_index, including flushes. Producer data
    // becomes visible through the release/acquire index pair, never a mutex.
    atomic_store_explicit(&ring->read_index,read+consume,memory_order_release);
    atomic_fetch_add_explicit(&ring->read,consume,memory_order_relaxed);
    if (!paused) atomic_fetch_add_explicit(&ring->underrun,frames-consume,memory_order_relaxed);
}
void jn_phase0_audio_pause(JNPhase0Audio *ring,int paused) {
    if (!ring) return;
    atomic_store_explicit(&ring->paused,!!paused,memory_order_release);
    atomic_store_explicit(&ring->flush,1,memory_order_release);
}
JNPhase0AudioStats jn_phase0_audio_stats(JNPhase0Audio *ring) {
    JNPhase0AudioStats out={0}; if (!ring) return out;
    out.written=atomic_load_explicit(&ring->written,memory_order_relaxed);
    out.read=atomic_load_explicit(&ring->read,memory_order_relaxed);
    out.underrun=atomic_load_explicit(&ring->underrun,memory_order_relaxed);
    out.dropped=atomic_load_explicit(&ring->dropped,memory_order_relaxed);
    uint64_t read=atomic_load_explicit(&ring->read_index,memory_order_acquire);
    uint64_t write=atomic_load_explicit(&ring->write_index,memory_order_acquire);
    if (write>=read && write-read<=CAPACITY) out.queued=(uint32_t)(write-read);
    return out;
}
