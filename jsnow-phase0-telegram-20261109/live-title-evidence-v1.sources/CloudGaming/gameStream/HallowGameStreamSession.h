// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include "HallowH264Adapter.h"
#include "HallowOpusAdapter.h"

typedef struct HallowStreamSession HallowStreamSession;
typedef struct {
    // Borrowed only for Start. Start/Stop must run on one non-callback lane.
    const char *address, *version, *rtspURL;
    int width, height, fps, bitrateKbps;
    unsigned char inputKey[16], inputIV[16];
} HallowStreamParameters;
typedef struct {
    void *context;
    // All pointers borrow callback memory. Consume/copy before returning.
    // Return DR_NEED_IDR if compressed video could not be accepted.
    int (*video)(void *, const unsigned char *, const HallowH264Frame *);
    void (*audio)(void *, const float *, int samplesPerChannel);
    void (*event)(void *, int event, int value);
} HallowStreamCallbacks;
enum { HALLOW_STREAM_CONNECTED = 1, HALLOW_STREAM_TERMINATED = 2,
       HALLOW_STREAM_STAGE_FAILED = 3, HALLOW_STREAM_POOR_NETWORK = 4 };

HallowStreamSession *HallowStreamCreate(const HallowStreamCallbacks *callbacks);
// Reject concurrent sessions; Moonlight's connection core is process-global.
// Call Stop even after Start fails. Callbacks must never synchronously stop.
int HallowStreamStart(HallowStreamSession *, const HallowStreamParameters *);
// Thread-safe request to interrupt setup; Stop still joins/cleans up on its lane.
void HallowStreamInterrupt(HallowStreamSession *);
void HallowStreamStop(HallowStreamSession *);
// Destroy only after Stop and all callers have finished; never in a callback.
void HallowStreamDestroy(HallowStreamSession *);
// One standard gamepad; all states, including neutral release, sent explicitly.
int HallowStreamController(HallowStreamSession *, unsigned buttons,
    unsigned char leftTrigger, unsigned char rightTrigger,
    short leftX, short leftY, short rightX, short rightY);
