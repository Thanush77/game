// SPDX-License-Identifier: GPL-3.0-or-later
// Exercises real connection initialization/failure/cleanup, without a game host.
#include "Limelight.h"
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>

static int failedStage, failedError, started;
static void stageFailed(int stage, int error) {
    failedStage = stage;
    failedError = error;
}
static void connectionStarted(void) { started++; }
static void logMessage(const char *format, ...) {
    va_list args;
    va_start(args, format);
    vfprintf(stderr, format, args);
    va_end(args);
}

int main(int argc, char **argv) {
    if (argc != 2) return 2;
    char *end;
    long port = strtol(argv[1], &end, 10);
    if (*end || port < 1 || port > 65535) return 2;
    char url[96];
    snprintf(url, sizeof(url), "rtsp://127.0.0.1:%ld", port);
    for (int attempt = 0; attempt < 2; attempt++) {
        STREAM_CONFIGURATION config;
        SERVER_INFORMATION server;
        CONNECTION_LISTENER_CALLBACKS callbacks;
        LiInitializeStreamConfiguration(&config);
        LiInitializeServerInformation(&server);
        LiInitializeConnectionCallbacks(&callbacks);
        config.width = 1280; config.height = 720; config.fps = 60;
        config.bitrate = 10000; config.packetSize = 1024;
        config.streamingRemotely = STREAM_CFG_LOCAL;
        config.audioConfiguration = AUDIO_CONFIGURATION_STEREO;
        config.supportedVideoFormats = VIDEO_FORMAT_H264;
        config.encryptionFlags = ENCFLG_ALL;
        server.address = "127.0.0.1";
        server.serverInfoAppVersion = "7.1.431.0";
        server.serverCodecModeSupport = SCM_H264;
        server.rtspSessionUrl = url;
        callbacks.stageFailed = stageFailed;
        callbacks.connectionStarted = connectionStarted;
        callbacks.logMessage = logMessage;
        failedStage = failedError = 0;
        // Only a loopback fixture sends the expected RTSP 503 response.
        int result = LiStartConnection(&server, &config, &callbacks,
                                      NULL, NULL, NULL, 0, NULL, 0);
        LiStopConnection();
        if (result != 503 || failedStage != STAGE_RTSP_HANDSHAKE ||
            failedError != 503 || started != 0) {
            fprintf(stderr, "Unexpected result=%d stage=%d error=%d started=%d\n",
                    result, failedStage, failedError, started);
            return 1;
        }
    }
    puts("{\"attempts\":2,\"expectedRTSPFailures\":2,\"connectionStartedCallbacks\":0,\"liveGameStream\":false}");
    return 0;
}
