// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include "Limelight.h"
#include <stddef.h>

#define HALLOW_OPUS_MAX_PACKET 8192
#define HALLOW_OPUS_MAX_SAMPLES 2880

typedef struct HallowOpusDecoder HallowOpusDecoder;
typedef struct {
    // Interleaved stereo floats, borrowed until the next decode or destroy.
    const float *interleaved;
    int samplesPerChannel;
    bool concealed;
} HallowOpusFrame;

// Single-owner, fixed-buffer decoder. Accept only negotiated stereo 48 kHz.
HallowOpusDecoder *HallowOpusCreate(const OPUS_MULTISTREAM_CONFIGURATION *config);
void HallowOpusDestroy(HallowOpusDecoder *decoder);
// A NULL packet with zero bytes is the core's packet-loss concealment request.
// No allocation occurs here. Return zero on success; result is empty on error.
int HallowOpusDecode(HallowOpusDecoder *decoder, const void *packet,
                    int length, HallowOpusFrame *result);
