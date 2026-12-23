// SPDX-License-Identifier: GPL-3.0-or-later
#include "HallowGameStreamSession.h"
#include <pthread.h>
#include <stdatomic.h>
#include <stdlib.h>
#include <string.h>

struct HallowStreamSession {
    HallowStreamCallbacks callbacks;
    HallowH264State h264;
    HallowOpusDecoder *opus;
    unsigned char scratch[HALLOW_H264_MAX_FRAME], avcc[HALLOW_H264_MAX_FRAME];
    atomic_bool interrupted, connected;
    int width, height, fps;
    unsigned callbacksInFlight;
};
static pthread_mutex_t ownership = PTHREAD_MUTEX_INITIALIZER;
static pthread_mutex_t lifecycle = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t drained = PTHREAD_COND_INITIALIZER;
static HallowStreamSession *active;

static HallowStreamSession *take(void) {
    pthread_mutex_lock(&ownership);
    HallowStreamSession *s = active;
    if (s) s->callbacksInFlight++;
    pthread_mutex_unlock(&ownership);
    return s;
}
static void release(HallowStreamSession *s) {
    pthread_mutex_lock(&ownership);
    if (!--s->callbacksInFlight) pthread_cond_broadcast(&drained);
    pthread_mutex_unlock(&ownership);
}
static void event(int kind, int value) {
    HallowStreamSession *s = take();
    if (!s) return;
    if (kind == HALLOW_STREAM_CONNECTED) atomic_store(&s->connected, true);
    if (kind == HALLOW_STREAM_TERMINATED) atomic_store(&s->connected, false);
    if (s->callbacks.event) s->callbacks.event(s->callbacks.context, kind, value);
    release(s);
}
static void connected(void) { event(HALLOW_STREAM_CONNECTED, 0); }
static void terminated(int error) { event(HALLOW_STREAM_TERMINATED, error); }
static void failed(int stage, int error) {
    (void)stage; event(HALLOW_STREAM_STAGE_FAILED, error);
}
static void network(int status) { event(HALLOW_STREAM_POOR_NETWORK, status); }
static void starting(int stage) {
    (void)stage;
    HallowStreamSession *s = take();
    if (!s) return;
    if (atomic_load(&s->interrupted)) LiInterruptConnection();
    release(s);
}
static int videoSetup(int format, int width, int height, int fps, void *context, int flags) {
    (void)flags;
    HallowStreamSession *s = context;
    return format == VIDEO_FORMAT_H264 && width == s->width && height == s->height && fps == s->fps ? 0 : -1;
}
static int video(PDECODE_UNIT unit) {
    HallowStreamSession *s = take();
    if (!s) return DR_NEED_IDR;
    HallowH264Frame frame;
    int result = DR_NEED_IDR;
    if (!atomic_load(&s->interrupted) &&
        HallowH264Convert(&s->h264, unit, s->scratch, sizeof(s->scratch),
                         s->avcc, sizeof(s->avcc), &frame) == DR_OK)
        result = s->callbacks.video(s->callbacks.context, s->avcc, &frame);
    if (result != DR_OK) { HallowH264RequireIdr(&s->h264); result = DR_NEED_IDR; }
    release(s);
    return result;
}
static int audioSetup(int config, POPUS_MULTISTREAM_CONFIGURATION const opus, void *context, int flags) {
    (void)flags;
    HallowStreamSession *s = context;
    if (config != AUDIO_CONFIGURATION_STEREO) return -1;
    s->opus = HallowOpusCreate(opus);
    return s->opus ? 0 : -1;
}
static void audio(char *packet, int length) {
    HallowStreamSession *s = take();
    if (!s) return;
    HallowOpusFrame pcm;
    if (!atomic_load(&s->interrupted) && HallowOpusDecode(s->opus, packet, length, &pcm) == 0)
        s->callbacks.audio(s->callbacks.context, pcm.interleaved, pcm.samplesPerChannel);
    release(s);
}
HallowStreamSession *HallowStreamCreate(const HallowStreamCallbacks *callbacks) {
    if (!callbacks || !callbacks->video || !callbacks->audio) return NULL;
    HallowStreamSession *s = calloc(1, sizeof(*s));
    if (s) {
        s->callbacks = *callbacks;
        atomic_init(&s->interrupted, false); atomic_init(&s->connected, false);
        HallowH264Initialize(&s->h264);
    }
    return s;
}
int HallowStreamStart(HallowStreamSession *s, const HallowStreamParameters *p) {
    if (!s || !p || !p->address || !*p->address || !p->version || !p->rtspURL ||
        (p->width != 640 && p->width != 1280 && p->width != 1920) ||
        p->height != p->width * 9 / 16 ||
        (p->fps != 30 && p->fps != 60 && p->fps != 90 && p->fps != 120) ||
        p->bitrateKbps < 1000 || p->bitrateKbps > 80000) return -1;
    if (pthread_mutex_trylock(&lifecycle)) return -2;
    pthread_mutex_lock(&ownership);
    if (active || atomic_load(&s->interrupted)) {
        pthread_mutex_unlock(&ownership); pthread_mutex_unlock(&lifecycle); return -2;
    }
    active = s;
    pthread_mutex_unlock(&ownership);
    s->width = p->width; s->height = p->height; s->fps = p->fps;
    STREAM_CONFIGURATION config; SERVER_INFORMATION server;
    DECODER_RENDERER_CALLBACKS vc; AUDIO_RENDERER_CALLBACKS ac; CONNECTION_LISTENER_CALLBACKS cc;
    LiInitializeStreamConfiguration(&config); LiInitializeServerInformation(&server);
    LiInitializeVideoCallbacks(&vc); LiInitializeAudioCallbacks(&ac); LiInitializeConnectionCallbacks(&cc);
    config.width = p->width; config.height = p->height; config.fps = p->fps;
    config.bitrate = p->bitrateKbps; config.packetSize = 1024;
    config.streamingRemotely = STREAM_CFG_AUTO; config.audioConfiguration = AUDIO_CONFIGURATION_STEREO;
    config.supportedVideoFormats = VIDEO_FORMAT_H264; config.encryptionFlags = ENCFLG_ALL;
    config.colorSpace = COLORSPACE_REC_709; config.colorRange = COLOR_RANGE_LIMITED;
    memcpy(config.remoteInputAesKey, p->inputKey, 16); memcpy(config.remoteInputAesIv, p->inputIV, 16);
    server.address = p->address; server.serverInfoAppVersion = p->version;
    server.rtspSessionUrl = p->rtspURL; server.serverCodecModeSupport = SCM_H264;
    vc.setup = videoSetup; vc.submitDecodeUnit = video;
    // Dedicated core decoder threads; conversion/Opus never block receive threads.
    ac.init = audioSetup; ac.decodeAndPlaySample = audio;
    ac.capabilities = CAPABILITY_SUPPORTS_ARBITRARY_AUDIO_DURATION;
    cc.stageStarting = starting; cc.stageFailed = failed; cc.connectionStarted = connected;
    cc.connectionTerminated = terminated; cc.connectionStatusUpdate = network;
    int result = LiStartConnection(&server, &config, &cc, &vc, &ac, s, 0, s, 0);
    pthread_mutex_unlock(&lifecycle);
    return result;
}
void HallowStreamInterrupt(HallowStreamSession *s) {
    if (!s) return;
    pthread_mutex_lock(&ownership);
    atomic_store(&s->interrupted, true);
    if (active == s) LiInterruptConnection();
    pthread_mutex_unlock(&ownership);
}
void HallowStreamStop(HallowStreamSession *s) {
    if (!s) return;
    HallowStreamInterrupt(s);
    pthread_mutex_lock(&lifecycle);
    pthread_mutex_lock(&ownership);
    bool ours = active == s;
    pthread_mutex_unlock(&ownership);
    if (ours) {
        atomic_store(&s->connected, false);
        LiStopConnection();
        pthread_mutex_lock(&ownership);
        active = NULL;
        while (s->callbacksInFlight) pthread_cond_wait(&drained, &ownership);
        pthread_mutex_unlock(&ownership);
        HallowOpusDestroy(s->opus); s->opus = NULL;
        HallowH264Initialize(&s->h264);
    }
    pthread_mutex_unlock(&lifecycle);
}
void HallowStreamDestroy(HallowStreamSession *s) {
    if (!s) return;
    HallowStreamStop(s);
    memset(s, 0, sizeof(*s)); free(s);
}
int HallowStreamController(HallowStreamSession *s, unsigned buttons,
    unsigned char lt, unsigned char rt, short lx, short ly, short rx, short ry) {
    // Protect check+send against Stop and another session taking ownership.
    pthread_mutex_lock(&ownership);
    int result = -1;
    if (s && active == s && atomic_load(&s->connected) && !atomic_load(&s->interrupted))
        result = LiSendMultiControllerEvent(0, 1, (int)buttons, lt, rt, lx, ly, rx, ry);
    pthread_mutex_unlock(&ownership);
    return result;
}
