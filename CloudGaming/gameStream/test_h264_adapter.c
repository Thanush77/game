// SPDX-License-Identifier: GPL-3.0-or-later
#include "HallowH264Adapter.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

static unsigned char key[] = {0,0,0,1,0x67,0x64,0x1f,0x42,0,0,1,0x68,0xab,0,0,0,1,0x65,0x88,0x33};
static unsigned char pframe[] = {0,0,1,0x41,0x9a,0x23};
static unsigned char scratch[HALLOW_H264_MAX_FRAME], output[HALLOW_H264_MAX_FRAME];
static HallowH264State state;
static HallowH264Frame frame;
static int convert(DECODE_UNIT *unit, size_t capacity) {
    return HallowH264Convert(&state, unit, scratch, sizeof(scratch), output, capacity, &frame);
}
static DECODE_UNIT unitFor(unsigned char *bytes, size_t size, int type, LENTRY *entry) {
    *entry = (LENTRY){.data=(char*)bytes,.length=(int)size,.bufferType=BUFFER_TYPE_PICDATA};
    return (DECODE_UNIT){.bufferList=entry,.fullLength=(int)size,.frameType=type,
                         .frameNumber=42,.presentationTimeUs=1000000};
}
int main(void) {
    LENTRY entry, parts[sizeof(key)];
    DECODE_UNIT unit = unitFor(key,sizeof(key),FRAME_TYPE_IDR,&entry);
    // Every possible fragment boundary, including one-byte start-code pieces.
    for (size_t split=1; split<sizeof(key); split++) {
        parts[0]=(LENTRY){.data=(char*)key,.length=(int)split,.next=&parts[1]};
        parts[1]=(LENTRY){.data=(char*)key+split,.length=(int)(sizeof(key)-split)};
        unit.bufferList=parts; HallowH264Initialize(&state);
        assert(convert(&unit,sizeof(output))==DR_OK);
        unsigned char expected[]={0,0,0,3,0x65,0x88,0x33};
        assert(frame.avccLength==sizeof(expected) && !memcmp(output,expected,sizeof(expected)));
        assert(frame.spsLength==4 && frame.ppsLength==2 && frame.keyframe && frame.frameNumber==42);
    }
    for (size_t i=0;i<sizeof(key);i++) parts[i]=(LENTRY){.data=(char*)key+i,.length=1,.next=i+1<sizeof(key)?&parts[i+1]:NULL};
    unit.bufferList=parts; assert(convert(&unit,sizeof(output))==DR_OK);
    HallowH264State verified=state;
    DECODE_UNIT predictive=unitFor(pframe,sizeof(pframe),FRAME_TYPE_PFRAME,&entry);
    assert(convert(&predictive,sizeof(output))==DR_OK && !frame.keyframe && frame.avccLength==7);
    HallowH264RequireIdr(&state);
    assert(convert(&predictive,sizeof(output))==DR_NEED_IDR && !frame.avccLength);
    assert(convert(&unit,sizeof(output))==DR_OK);
    assert(convert(&unit,6)==DR_NEED_IDR && !frame.avccLength && state.needsIdr);
    assert(!memcmp(state.sps,verified.sps,sizeof(state.sps)));
    assert(convert(&predictive,sizeof(output))==DR_NEED_IDR);
    assert(convert(&unit,sizeof(output))==DR_OK);
    int original=unit.fullLength;
    unit.fullLength--; assert(convert(&unit,sizeof(output))==DR_NEED_IDR);
    unit.fullLength=original+1; assert(convert(&unit,sizeof(output))==DR_NEED_IDR);
    unit.fullLength=HALLOW_H264_MAX_FRAME+1; assert(convert(&unit,sizeof(output))==DR_NEED_IDR);
    unit.fullLength=original; parts[sizeof(key)-1].next=parts;
    assert(convert(&unit,sizeof(output))==DR_NEED_IDR); parts[sizeof(key)-1].next=NULL;
    assert(HallowH264Convert(&state,&unit,scratch,sizeof(scratch),scratch,sizeof(scratch),&frame)==DR_NEED_IDR);
    unit.hdrActive=true; assert(convert(&unit,sizeof(output))==DR_NEED_IDR); unit.hdrActive=false;
    unit.presentationTimeUs=UINT64_MAX; assert(convert(&unit,sizeof(output))==DR_NEED_IDR); unit.presentationTimeUs=1000000;
    // No truncation, empty NAL, forbidden bit or wrong IDR metadata accepted.
    unsigned char saved=key[17]; key[17]=0xe5; assert(convert(&unit,sizeof(output))==DR_NEED_IDR); key[17]=saved;
    unit.frameType=FRAME_TYPE_PFRAME; assert(convert(&unit,sizeof(output))==DR_NEED_IDR); unit.frameType=FRAME_TYPE_IDR;
    for (size_t n=1;n<sizeof(key);n++) {
        LENTRY truncated; DECODE_UNIT u=unitFor(key,n,FRAME_TYPE_IDR,&truncated);
        int result=convert(&u,sizeof(output));
        assert(result==DR_OK || (result==DR_NEED_IDR && !frame.avccLength));
        // Payload syntax is validated by VideoToolbox, not by this framer.
    }
    assert(convert(&unit,sizeof(output))==DR_OK && !state.needsIdr);
    puts("{\"fragmentSplits\":19,\"malformedAndRecoveryControls\":true,\"hardwareDecodeTest\":false}");
    return 0;
}
