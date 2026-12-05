// SPDX-License-Identifier: GPL-3.0-or-later
#include "HallowOpusAdapter.h"
#include <opus_multistream.h>
#include <math.h>
#include <stdlib.h>
#include <string.h>

struct HallowOpusDecoder {
    OpusMSDecoder *opus;
    int samples;
    float pcm[HALLOW_OPUS_MAX_SAMPLES * 2];
};

HallowOpusDecoder *HallowOpusCreate(const OPUS_MULTISTREAM_CONFIGURATION *c) {
    if (!c || c->sampleRate != 48000 || c->channelCount != 2 ||
        c->streams != 1 || c->coupledStreams != 1 ||
        c->mapping[0] != 0 || c->mapping[1] != 1) return NULL;
    switch (c->samplesPerFrame) {
        case 120: case 240: case 480: case 960: case 1920: case 2880: break;
        default: return NULL;
    }
    HallowOpusDecoder *d = calloc(1, sizeof(*d));
    if (!d) return NULL;
    int error = OPUS_OK;
    d->opus = opus_multistream_decoder_create(48000, 2, 1, 1, c->mapping, &error);
    if (!d->opus || error != OPUS_OK) { HallowOpusDestroy(d); return NULL; }
    d->samples = c->samplesPerFrame;
    return d;
}

void HallowOpusDestroy(HallowOpusDecoder *d) {
    if (!d) return;
    if (d->opus) opus_multistream_decoder_destroy(d->opus);
    memset(d, 0, sizeof(*d));
    free(d);
}

int HallowOpusDecode(HallowOpusDecoder *d, const void *packet, int length,
                    HallowOpusFrame *result) {
    if (!result) return -1;
    memset(result, 0, sizeof(*result));
    if (!d || length < 0 || length > HALLOW_OPUS_MAX_PACKET ||
        ((packet == NULL) != (length == 0))) return -1;
    // Reject a mismatched duration before advancing the decoder's state.
    if (packet && opus_packet_get_nb_samples(packet, length, 48000) != d->samples)
        return -1;
    int decoded = opus_multistream_decode_float(d->opus, packet, length, d->pcm,
                                                d->samples, 0);
    if (decoded != d->samples) return -1;
    for (int n = 0; n < decoded * 2; n++) {
        if (!isfinite(d->pcm[n])) return -1;
        d->pcm[n] = fmaxf(-1.0f, fminf(1.0f, d->pcm[n]));
    }
    result->interleaved = d->pcm;
    result->samplesPerChannel = decoded;
    result->concealed = packet == NULL;
    return 0;
}
