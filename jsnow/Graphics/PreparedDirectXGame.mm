#include "PreparedDirectXGame.h"
#include "PreparedGraphicsBackend.h"
#include "PreparedMetalSurface.h"
extern "C" {
#include "../Windows/PreparedWin32.h"
#include "../Windows/PreparedBackendRouter.h"
#include "../Windows/PreparedAddressSpace.h"
int jn_cpu_debugger_state(void);
}
#import <Foundation/Foundation.h>
#include <CommonCrypto/CommonDigest.h>
#include <pthread.h>
#include <unistd.h>

static pthread_mutex_t active_lock=PTHREAD_MUTEX_INITIALIZER;
static JNPreparedWin32 *active_windows;
static bool active_run;
int jn_prepared_directx_game_key(unsigned key,int down) {
    pthread_mutex_lock(&active_lock);
    int accepted=active_windows && jn_prepared_win32_key_state(active_windows,key,down);
    pthread_mutex_unlock(&active_lock);return accepted;
}
int jn_prepared_directx_game_close(void) {
    pthread_mutex_lock(&active_lock);
    int accepted=active_windows && jn_prepared_win32_close(active_windows);
    pthread_mutex_unlock(&active_lock);return accepted;
}
int jn_prepared_directx_game_run(const char *folder,const char *cache,const char *path,int automated) {
    if(!folder || !cache || !path || (automated!=0 && automated!=1))return 2;
    pthread_mutex_lock(&active_lock);
    if(active_run) { pthread_mutex_unlock(&active_lock);return 3; }
    active_run=true;pthread_mutex_unlock(&active_lock);
    @autoreleasepool {
        int before=jn_cpu_debugger_state();double began=NSProcessInfo.processInfo.systemUptime;
        int native_display=jn_prepared_metal_surface_begin();
        JNPreparedResult result={};JNPreparedGraphicsStats graphics_stats={};
        int status=JN_PREPARED_INPUT;unsigned slices=0,input_stage=0;bool cancelled=false;
        NSString *bundle=[NSString stringWithUTF8String:folder],*destination=[NSString stringWithUTF8String:path];
        NSData *original=[NSData dataWithContentsOfFile:[bundle stringByAppendingPathComponent:@"pong.exe"]];
        JNPreparedWin32 *windows=nullptr;JNPreparedGraphics *graphics=nullptr;
        JNPreparedBackendRouter *router=nullptr;JNPreparedSession *session=nullptr;
        if(before==0 && original && original.length==jn_prepared_original_size && !memcmp(original.bytes,jn_prepared_original,original.length)) {
            windows=jn_prepared_win32_create();graphics=jn_prepared_graphics_create(cache);
            if(windows && graphics && jn_prepared_win32_program(windows,"pong.exe")) {
                JNPreparedBackendRoute routes[2]={};
                routes[0].backend=jn_prepared_win32_backend(windows);routes[0].range_count=1;
                routes[0].ranges[0]={JN_PREPARED_HEAP_BASE,JN_PREPARED_HEAP_BYTES};
                routes[1].backend=jn_prepared_graphics_backend(graphics);routes[1].range_count=2;
                routes[1].ranges[0]={JN_PREPARED_GRAPHICS_OBJECT_BASE,JN_PREPARED_GRAPHICS_OBJECT_BYTES};
                routes[1].ranges[1]={JN_PREPARED_GRAPHICS_MAP_BASE,JN_PREPARED_GRAPHICS_MAP_BYTES};
                router=jn_prepared_backend_router_create(routes,2);
                if(router) {
                    JNPreparedBackend backend=jn_prepared_backend_router_backend(router);
                    session=jn_prepared_session_create((const uint8_t *)original.bytes,original.length,&backend,&status);
                }
            }
        }
        if(session) {
            pthread_mutex_lock(&active_lock);active_windows=windows;pthread_mutex_unlock(&active_lock);
            do {
                @autoreleasepool { status=jn_prepared_session_step(session,8192,&result); }
                slices++;jn_prepared_graphics_stats(graphics,&graphics_stats);
                if(automated) {
                    const unsigned thresholds[]={1,5,6,10,360};
                    while(input_stage<5 && graphics_stats.presents>=thresholds[input_stage]) {
                        switch(input_stage++) {
                            case 0:jn_prepared_directx_game_key('S',1);break;
                            case 1:jn_prepared_directx_game_key('S',0);break;
                            case 2:jn_prepared_directx_game_key('W',1);break;
                            case 3:jn_prepared_directx_game_key('W',0);break;
                            case 4:jn_prepared_directx_game_close();break;
                        }
                    }
                }
                if(NSProcessInfo.processInfo.systemUptime-began>(automated ? 60 : 14400) && !cancelled) {
                    jn_prepared_session_cancel(session);cancelled=true;
                }
            } while(status==JN_PREPARED_BUDGET);
            pthread_mutex_lock(&active_lock);active_windows=nullptr;pthread_mutex_unlock(&active_lock);
        }
        jn_prepared_graphics_stats(graphics,&graphics_stats);
        NSString *graphicsPath=[destination stringByAppendingString:@".graphics.json"];
        int graphics_written=jn_prepared_graphics_write_report(graphics,graphicsPath.UTF8String);
        int presentation_written=jn_prepared_metal_surface_write_report([destination stringByAppendingString:@".presentation.json"].UTF8String);
        int after=jn_cpu_debugger_state();
        BOOL passed=native_display && presentation_written && !status && result.exited && !result.exit_code && !result.interpreter_instructions && graphics_stats.presents>=16 &&
            graphics_stats.unique_frames>=8 && !graphics_stats.failure[0] && !graphics_stats.live_handles && before==0 && after==0 && (!automated || input_stage==5);
        const JNPreparedImport *missing=nullptr;
        for(size_t i=0;i<jn_prepared_import_count;i++)if(result.stop_target==UINT64_C(0x7fff00000000)+jn_prepared_imports[i].function)missing=jn_prepared_imports+i;
        NSDictionary *report=@{@"schema":@"jsnow.prepared-directx-game/1",@"runID":NSUUID.UUID.UUIDString,@"processID":@(getpid()),
            @"build":[NSBundle.mainBundle objectForInfoDictionaryKey:@"CFBundleVersion"] ?: @"unknown",
            @"status":passed ? @"REAL_DIRECTX_GAME_RENDER_INPUT_EXIT_COMPLETED" : @"REAL_DIRECTX_GAME_STOPPED",@"passed":@(passed),
            @"automatedInputs":@(automated),@"automatedInputStages":@(input_stage),@"cancelled":@(cancelled),
            @"inputSHA256":[NSString stringWithUTF8String:jn_prepared_input_sha256],@"runtimeStatus":@(status),
            @"nativeInstructions":@(result.native_instructions),@"interpreterInstructions":@(result.interpreter_instructions),@"apiCalls":@(result.api_calls),
            @"tlsCallbacksCompleted":@(result.tls_callbacks_completed),@"slices":@(slices),@"windowsExited":@(result.exited),@"windowsExitCode":@(result.exit_code),
            @"stopAddress":[NSString stringWithFormat:@"0x%llx",result.stop_address],@"stopTarget":[NSString stringWithFormat:@"0x%llx",result.stop_target],
            @"missingLibrary":missing ? [NSString stringWithUTF8String:missing->library] : @"",@"missingFunction":missing ? [NSString stringWithUTF8String:missing->name] : @"",
            @"draws":@(graphics_stats.draws),@"presents":@(graphics_stats.presents),@"capturedFrames":@(graphics_stats.captured_frames),@"uniqueGPUFrames":@(graphics_stats.unique_frames),
            @"liveGraphicsHandles":@(graphics_stats.live_handles),@"graphicsError":[NSString stringWithUTF8String:graphics_stats.failure],@"graphicsReportWritten":@(graphics_written),
            @"nativeMetalDisplayActive":@(native_display),@"presentationReportWritten":@(presentation_written),
            @"elapsedSeconds":@(NSProcessInfo.processInfo.systemUptime-began),@"debuggerBefore":@(before),@"debuggerAfter":@(after),
            @"runtimeCodeGeneration":@NO,@"AAAQualified":@NO,@"fpsQualified":@NO,@"longSessionHeatQualified":@NO,@"uploadIntegrated":@NO};
        NSData *encoded=[NSJSONSerialization dataWithJSONObject:report options:NSJSONWritingPrettyPrinted|NSJSONWritingSortedKeys error:nil];
        BOOL saved=encoded && [encoded writeToFile:destination options:NSDataWritingAtomic error:nil];
        jn_prepared_session_destroy(session);jn_prepared_backend_router_destroy(router);jn_prepared_win32_destroy(windows);jn_prepared_graphics_destroy(graphics);
        pthread_mutex_lock(&active_lock);active_run=false;pthread_mutex_unlock(&active_lock);
        return saved ? (passed ? 0 : 1) : 2;
    }
}
