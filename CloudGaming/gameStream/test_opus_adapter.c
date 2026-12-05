// SPDX-License-Identifier: GPL-3.0-or-later
#include "HallowOpusAdapter.h"
#include <opus_multistream.h>
#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <string.h>

static OPUS_MULTISTREAM_CONFIGURATION config(int samples) {
    OPUS_MULTISTREAM_CONFIGURATION c = {0};
    c.sampleRate = 48000; c.channelCount = 2; c.streams = c.coupledStreams = 1;
    c.samplesPerFrame = samples; c.mapping[0] = 0; c.mapping[1] = 1;
    return c;
}

int main(void) {
    const int durations[] = {120,240,480,960,1920,2880};
    int totalPackets = 0, concealedPackets = 0;
    double weakestSeparation = 1e20;
    for (unsigned v = 0; v < sizeof(durations)/sizeof(durations[0]); v++) {
        const int samples = durations[v];
        OPUS_MULTISTREAM_CONFIGURATION c = config(samples);
        HallowOpusDecoder *d = HallowOpusCreate(&c); assert(d);
        int error = 0;
        OpusMSEncoder *encoder = opus_multistream_encoder_create(48000, 2, 1, 1,
                                                                c.mapping, OPUS_APPLICATION_RESTRICTED_LOWDELAY, &error);
        assert(encoder && error == OPUS_OK);
        assert(opus_multistream_encoder_ctl(encoder, OPUS_SET_BITRATE(192000)) == OPUS_OK);
        assert(opus_multistream_encoder_ctl(encoder, OPUS_SET_VBR(0)) == OPUS_OK);
        float pcm[HALLOW_OPUS_MAX_SAMPLES * 2]; unsigned char packet[HALLOW_OPUS_MAX_PACKET];
        // Measure channel separation with independent 440/660 Hz source tones.
        double real[2][2] = {{0}}, imag[2][2] = {{0}}, energy[2] = {0};
        int measured = 0;
        for (int frame = 0; frame < 80; frame++) {
            for (int n = 0; n < samples; n++) for (int ch = 0; ch < 2; ch++)
                pcm[2*n+ch] = (float)(0.4*sin(2*M_PI*(ch ? 660 : 440)*(frame*samples+n)/48000.0));
            int bytes = opus_multistream_encode_float(encoder, pcm, samples, packet, sizeof(packet));
            assert(bytes > 0);
            HallowOpusFrame output;
            assert(HallowOpusDecode(d, packet, bytes, &output) == 0);
            assert(output.samplesPerChannel == samples && !output.concealed);
            totalPackets++;
            if (frame >= 20) {
                for (int n = 0; n < samples; n++) for (int ch = 0; ch < 2; ch++) {
                    double x = output.interleaved[2*n+ch]; assert(isfinite(x) && fabs(x) <= 1);
                    energy[ch] += x*x;
                    for (int tone = 0; tone < 2; tone++) {
                        double angle = 2*M_PI*(tone ? 660 : 440)*(frame*samples+n)/48000.0;
                        real[ch][tone] += x*cos(angle); imag[ch][tone] += x*sin(angle);
                    }
                }
                measured += samples;
            }
        }
        for (int ch = 0; ch < 2; ch++) {
            double intended = hypot(real[ch][ch],imag[ch][ch]);
            double other = hypot(real[ch][1-ch],imag[ch][1-ch]);
            double separation = intended/fmax(other,1e-10);
            assert(separation > 20 && energy[ch]/measured > .02 && energy[ch]/measured < .2);
            if (separation < weakestSeparation) weakestSeparation = separation;
        }
        HallowOpusFrame output;
        assert(HallowOpusDecode(d, NULL, 0, &output) == 0 && output.concealed);
        assert(output.samplesPerChannel == samples); concealedPackets++;
        assert(HallowOpusDecode(d, packet, -1, &output) != 0 && !output.interleaved);
        assert(HallowOpusDecode(d, packet, HALLOW_OPUS_MAX_PACKET+1, &output) != 0);
        assert(HallowOpusDecode(d, NULL, 3, &output) != 0);
        assert(HallowOpusDecode(d, packet, 0, &output) != 0);
        unsigned char invalid[] = {0xff,0xff,0xff};
        assert(HallowOpusDecode(d, invalid, sizeof(invalid), &output) != 0);
        HallowOpusDestroy(d); opus_multistream_encoder_destroy(encoder);
    }
    OPUS_MULTISTREAM_CONFIGURATION c = config(241); assert(!HallowOpusCreate(&c));
    c = config(240); c.sampleRate = 44100; assert(!HallowOpusCreate(&c));
    c = config(240); c.mapping[0] = 1; assert(!HallowOpusCreate(&c));
    c = config(240); c.channelCount = 6; assert(!HallowOpusCreate(&c));
    assert(!HallowOpusCreate(NULL)); HallowOpusDestroy(NULL);
    HallowOpusFrame output; assert(HallowOpusDecode(NULL, NULL, 0, &output) != 0);
    printf("{\"status\":\"PASS\",\"realEncodedDecodedPackets\":%d,\"packetLossConcealments\":%d,\"negotiatedDurations\":6,\"weakestToneChannelSeparation\":%.2f,\"sanitizerControls\":true}\n",
           totalPackets, concealedPackets, weakestSeparation);
    return 0;
}
