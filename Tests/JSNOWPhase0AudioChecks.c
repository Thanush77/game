// SPDX-License-Identifier: GPL-3.0-or-later
#include "PlayerBridge.h"
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <pthread.h>
#include <sched.h>

static void *producer(void *context) {
    JNPhase0Audio *ring=context;
    int16_t data[254];
    for (int batch=0;batch<2000;batch++) {
        for (int i=0;i<127;i++) { data[i*2]=(int16_t)((batch*127+i)%30000); data[i*2+1]=(int16_t)-data[i*2]; }
        while (!jn_phase0_audio_push(ring,data,127)) sched_yield();
    }
    return NULL;
}
int main(void) {
    JNPhase0Audio *ring=jn_phase0_audio_create(); assert(ring);
    float left[8192],right[8192]; int16_t input[8192*2];
    for (int i=0;i<8192;i++) { input[i*2]=(int16_t)(i-4096); input[i*2+1]=(int16_t)(4096-i); }
    assert(jn_phase0_audio_push(ring,input,8192)==8192);
    assert(jn_phase0_audio_push(ring,input,1)==0);
    jn_phase0_audio_render(ring,left,right,8192);
    for (int i=0;i<8192;i++) { assert(left[i]==input[i*2]/32768.0f); assert(right[i]==input[i*2+1]/32768.0f); }
    jn_phase0_audio_render(ring,left,right,400);
    for (int i=0;i<400;i++) assert(left[i]==0 && right[i]==0);
    assert(jn_phase0_audio_stats(ring).underrun==400);
    jn_phase0_audio_pause(ring,1); assert(!jn_phase0_audio_push(ring,input,400));
    jn_phase0_audio_render(ring,left,right,400); assert(jn_phase0_audio_stats(ring).underrun==400);
    jn_phase0_audio_pause(ring,0); jn_phase0_audio_render(ring,left,right,0);
    for (int batch=0;batch<100;batch++) {
        assert(jn_phase0_audio_push(ring,input,400)==400);
        jn_phase0_audio_render(ring,left,right,400);
        for (int i=0;i<400;i++) assert(left[i]==input[i*2]/32768.0f && right[i]==input[i*2+1]/32768.0f);
    }
    JNPhase0Audio *concurrent=jn_phase0_audio_create(); assert(concurrent);
    pthread_t thread; assert(!pthread_create(&thread,NULL,producer,concurrent));
    int received=0;
    while (received<127*2000) {
        if (jn_phase0_audio_stats(concurrent).queued<127) { sched_yield(); continue; }
        jn_phase0_audio_render(concurrent,left,right,127);
        for (int i=0;i<127;i++) {
            float expected=(float)((received+i)%30000)/32768.0f;
            assert(left[i]==expected && right[i]==-expected);
        }
        received+=127;
    }
    assert(!pthread_join(thread,NULL)); assert(jn_phase0_audio_stats(concurrent).read==254000);
    // Instances intentionally have process lifetime, matching the iOS render callback.
    puts("{\"status\":\"NATIVE_AUDIO_RING_BOUNDARY_WRAP_AND_CONCURRENT_SEQUENCE_VERIFIED\",\"concurrentFrames\":254000}");
    return 0;
}
