// SPDX-License-Identifier: GPL-3.0-or-later
// Real core through new session bridge, expected loopback RTSP 503 only.
#include "HallowGameStreamSession.h"
#include <stdio.h>
#include <stdlib.h>
static int failed, started;
static int video(void *ctx,const unsigned char *bytes,const HallowH264Frame *frame) {
    (void)ctx; (void)bytes; (void)frame; return DR_NEED_IDR;
}
static void audio(void *ctx,const float *pcm,int samples) { (void)ctx; (void)pcm; (void)samples; }
static void event(void *ctx,int kind,int value) {
    (void)ctx;
    if(kind==HALLOW_STREAM_STAGE_FAILED) failed=value;
    if(kind==HALLOW_STREAM_CONNECTED) started++;
}
int main(int argc,char **argv) {
    if(argc!=2) return 2;
    char *end; long port=strtol(argv[1],&end,10); if(*end || port<1 || port>65535) return 2;
    char url[96]; snprintf(url,sizeof(url),"rtsp://127.0.0.1:%ld",port);
    HallowStreamCallbacks cb={.video=video,.audio=audio,.event=event};
    HallowStreamParameters p={.address="127.0.0.1",.version="7.1.431.0",.rtspURL=url,
        .width=1280,.height=720,.fps=120,.bitrateKbps=20000};
    for(int n=0;n<2;n++) {
        HallowStreamSession *s=HallowStreamCreate(&cb); if(!s) return 1;
        failed=0; int result=HallowStreamStart(s,&p); HallowStreamDestroy(s);
        if(result!=503 || failed!=503 || started) return 1;
    }
    puts("{\"attempts\":2,\"expectedRTSPFailures\":2,\"fpsConfiguration\":120,\"connectionStartedCallbacks\":0,\"liveGameStream\":false}");
    return 0;
}
