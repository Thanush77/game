// SPDX-License-Identifier: GPL-3.0-or-later
// Deterministic core callback fixture, real H264 framer and Opus codec.
// Does not create a network session or prove performance.
#include "HallowGameStreamSession.h"
#include <assert.h>
#include <math.h>
#include <opus_multistream.h>
#include <stdio.h>
#include <string.h>

static DECODER_RENDERER_CALLBACKS vc;
static AUDIO_RENDERER_CALLBACKS ac;
static CONNECTION_LISTENER_CALLBACKS cc;
static int starts, stops, sends, interrupted, videos, audios, events, refuseVideo;
static int setupMismatch, failStart;
static unsigned lastButtons;
static STREAM_CONFIGURATION config;
void LiInitializeStreamConfiguration(PSTREAM_CONFIGURATION p) { memset(p,0,sizeof(*p)); }
void LiInitializeServerInformation(PSERVER_INFORMATION p) { memset(p,0,sizeof(*p)); }
void LiInitializeConnectionCallbacks(PCONNECTION_LISTENER_CALLBACKS p) { memset(p,0,sizeof(*p)); }
void LiInitializeVideoCallbacks(PDECODER_RENDERER_CALLBACKS p) { memset(p,0,sizeof(*p)); }
void LiInitializeAudioCallbacks(PAUDIO_RENDERER_CALLBACKS p) { memset(p,0,sizeof(*p)); }
void LiInterruptConnection(void) { interrupted++; }
void LiStopConnection(void) { stops++; }
int LiSendMultiControllerEvent(short n, short mask, int buttons, unsigned char lt, unsigned char rt,
    short lx, short ly, short rx, short ry) {
    assert(n==0 && mask==1); (void)lt; (void)rt; (void)lx; (void)ly; (void)rx; (void)ry;
    sends++; lastButtons=(unsigned)buttons; return 0;
}
int LiStartConnection(PSERVER_INFORMATION server, PSTREAM_CONFIGURATION c, PCONNECTION_LISTENER_CALLBACKS listener,
    PDECODER_RENDERER_CALLBACKS video, PAUDIO_RENDERER_CALLBACKS audio, void *vctx, int vf, void *actx, int af) {
    (void)vf; (void)af; starts++; config=*c; vc=*video; ac=*audio; cc=*listener;
    assert(!strcmp(server->address,"127.0.0.1"));
    assert(config.fps==120 && config.packetSize==1024 && (unsigned)config.encryptionFlags==ENCFLG_ALL);
    assert(config.supportedVideoFormats==VIDEO_FORMAT_H264 && config.streamingRemotely==STREAM_CFG_AUTO);
    assert(vc.capabilities==0 && (ac.capabilities & CAPABILITY_SUPPORTS_ARBITRARY_AUDIO_DURATION));
    if (failStart) { cc.stageFailed(STAGE_RTSP_HANDSHAKE,503); return 503; }
    int result=vc.setup(VIDEO_FORMAT_H264,1280,720,setupMismatch?60:120,vctx,0);
    if (setupMismatch) { assert(result!=0); return -3; }
    assert(result==0);
    OPUS_MULTISTREAM_CONFIGURATION opus={.sampleRate=48000,.channelCount=2,.streams=1,.coupledStreams=1,.samplesPerFrame=240,.mapping={0,1}};
    assert(ac.init(AUDIO_CONFIGURATION_STEREO,&opus,actx,0)==0);
    cc.connectionStarted(); return 0;
}
static int video(void *context, const unsigned char *data, const HallowH264Frame *frame) {
    assert(context==&events && frame->avccLength==7 && data[3]==3); videos++;
    return refuseVideo ? DR_NEED_IDR : DR_OK;
}
static void audio(void *context,const float *pcm,int samples) {
    assert(context==&events && samples==240);
    for(int n=0;n<samples*2;n++) assert(isfinite(pcm[n]) && fabsf(pcm[n])<=1);
    audios++;
}
static void event(void *context,int kind,int value) { assert(context==&events); (void)kind; (void)value; events++; }
static DECODE_UNIT unit(unsigned char *bytes,int length,int type,LENTRY *entry) {
    *entry=(LENTRY){.data=(char*)bytes,.length=length,.bufferType=BUFFER_TYPE_PICDATA};
    return (DECODE_UNIT){.bufferList=entry,.fullLength=length,.frameType=type,.frameNumber=1,.presentationTimeUs=8333};
}
int main(void) {
    HallowStreamCallbacks callbacks={.context=&events,.video=video,.audio=audio,.event=event};
    HallowStreamSession *a=HallowStreamCreate(&callbacks),*b=HallowStreamCreate(&callbacks);
    assert(a && b);
    HallowStreamParameters p={.address="127.0.0.1",.version="7.1.431.0",.rtspURL="rtsp://127.0.0.1:48010",
        .width=1280,.height=720,.fps=120,.bitrateKbps=20000};
    for(int n=0;n<16;n++) { p.inputKey[n]=(unsigned char)(n+1); p.inputIV[n]=(unsigned char)(31-n); }
    assert(HallowStreamController(a,1,0,0,0,0,0,0)!=0 && sends==0);
    assert(HallowStreamStart(a,&p)==0 && starts==1);
    assert(!memcmp(config.remoteInputAesKey,p.inputKey,16) && !memcmp(config.remoteInputAesIv,p.inputIV,16));
    assert(HallowStreamStart(b,&p)!=0 && starts==1);
    HallowStreamStop(b); assert(stops==0); // cannot stop another player's core
    assert(HallowStreamController(a,0x1000,0,0,123,-456,0,0)==0 && lastButtons==0x1000);
    unsigned char key[]={0,0,0,1,0x67,0x64,0x1f,0x42,0,0,1,0x68,0xab,0,0,0,1,0x65,0x88,0x33};
    unsigned char pred[]={0,0,1,0x41,0x9a,0x23};
    LENTRY kentry,pentry; DECODE_UNIT k=unit(key,sizeof(key),FRAME_TYPE_IDR,&kentry),f=unit(pred,sizeof(pred),FRAME_TYPE_PFRAME,&pentry);
    assert(vc.submitDecodeUnit(&f)==DR_NEED_IDR && videos==0);
    assert(vc.submitDecodeUnit(&k)==DR_OK && videos==1);
    refuseVideo=1; assert(vc.submitDecodeUnit(&f)==DR_NEED_IDR && videos==2);
    refuseVideo=0; assert(vc.submitDecodeUnit(&f)==DR_NEED_IDR && videos==2);
    assert(vc.submitDecodeUnit(&k)==DR_OK && videos==3);
    assert(vc.submitDecodeUnit(&f)==DR_OK && videos==4);
    int error; unsigned char mapping[]={0,1};
    OpusMSEncoder *encoder=opus_multistream_encoder_create(48000,2,1,1,mapping,OPUS_APPLICATION_RESTRICTED_LOWDELAY,&error);
    assert(encoder && error==OPUS_OK);
    float pcm[480]={0}; unsigned char packet[8192];
    int bytes=opus_multistream_encode_float(encoder,pcm,240,packet,sizeof(packet)); assert(bytes>0);
    ac.decodeAndPlaySample((char*)packet,bytes); assert(audios==1);
    ac.decodeAndPlaySample(NULL,0); assert(audios==2); // packet loss concealment
    opus_multistream_encoder_destroy(encoder);
    assert(HallowStreamController(a,0,0,0,0,0,0,0)==0 && lastButtons==0);
    HallowStreamInterrupt(a); assert(interrupted>0);
    int sent=sends;
    assert(HallowStreamController(a,1,0,0,0,0,0,0)!=0 && sends==sent);
    assert(vc.submitDecodeUnit(&k)==DR_NEED_IDR);
    HallowStreamStop(a); assert(stops==1);
    cc.connectionTerminated(0); // harmless after owner was detached
    HallowStreamStop(a); assert(stops==1);
    HallowStreamDestroy(a); HallowStreamDestroy(b);
    // Fresh object reconnects after failure; stale keys/codec state not reused.
    HallowStreamSession *c=HallowStreamCreate(&callbacks);
    setupMismatch=1; assert(HallowStreamStart(c,&p)!=0); HallowStreamDestroy(c);
    setupMismatch=0; failStart=1;
    c=HallowStreamCreate(&callbacks); assert(HallowStreamStart(c,&p)==503); HallowStreamDestroy(c);
    failStart=0; c=HallowStreamCreate(&callbacks);
    assert(HallowStreamStart(c,&p)==0); HallowStreamDestroy(c);
    puts("{\"fixtureOnly\":true,\"fpsConfiguration\":120,\"inputKeysAndNeutralRelease\":true,\"backpressureRequestsIDR\":true,\"opusAndLossConcealment\":true,\"exclusiveOwnershipAndFailureRecovery\":true,\"liveGameStream\":false,\"gameplayQualified\":false}");
}
