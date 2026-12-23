// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include "Limelight.h"
#include <stddef.h>

#define HALLOW_H264_MAX_FRAME 2097152
#define HALLOW_H264_MAX_PARAMETERS 1024
#define HALLOW_H264_MAX_FRAGMENTS 8192

typedef struct {
    unsigned char sps[HALLOW_H264_MAX_PARAMETERS], pps[HALLOW_H264_MAX_PARAMETERS];
    size_t spsLength, ppsLength;
    bool needsIdr;
} HallowH264State;

typedef struct {
    // Parameter pointers borrow state; valid until its next conversion/reset.
    const unsigned char *sps, *pps;
    size_t spsLength, ppsLength, avccLength;
    uint64_t presentationTimeUs;
    uint32_t frameNumber;
    bool keyframe;
} HallowH264Frame;

void HallowH264Initialize(HallowH264State *state);
void HallowH264RequireIdr(HallowH264State *state);

// Synchronous, single-owner API. Caller retains Moonlight's decode unit and
// owns two disjoint bounded buffers. No network, disk, allocation or decoding.
// DR_OK supplies a length-prefixed H264 access unit. Any failure supplies an
// empty result and DR_NEED_IDR; no new parameter sets are committed on failure.
int HallowH264Convert(HallowH264State *state, const DECODE_UNIT *unit,
                     unsigned char *scratch, size_t scratchCapacity,
                     unsigned char *avcc, size_t avccCapacity,
                     HallowH264Frame *result);
