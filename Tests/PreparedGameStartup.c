#include "PreparedPE.h"
#include "PreparedWin32.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static const JNPreparedImport *import_for(uint64_t token) {
    for(size_t index=0;index<jn_prepared_import_count;index++)
        if(token==UINT64_C(0x7fff00000000)+jn_prepared_imports[index].function)return jn_prepared_imports+index;
    return NULL;
}
typedef struct { JNPreparedWin32 *windows;uint64_t now,hashes[32],board_hashes[32];unsigned frames;const char *directory; } Observation;
static void present(void *opaque,const uint8_t *pixels,unsigned width,unsigned height) {
    Observation *observation=opaque;uint64_t hash=UINT64_C(14695981039346656037);
    for(size_t index=0;index<(size_t)width*height*4;index++) { hash^=pixels[index];hash*=UINT64_C(1099511628211); }
    if(observation->frames<32)observation->hashes[observation->frames]=hash;
    hash=UINT64_C(14695981039346656037);
    for(unsigned y=14;y<454 && y<height;y++)for(unsigned x=14;x<234 && x<width;x++)for(unsigned component=0;component<4;component++) {
        hash^=pixels[((size_t)y*width+x)*4+component];hash*=UINT64_C(1099511628211);
    }
    if(observation->frames<32)observation->board_hashes[observation->frames]=hash;
    if(observation->directory) {
        char path[4096];snprintf(path,sizeof(path),"%s/frame-%u.rgba",observation->directory,observation->frames);
        FILE *image=fopen(path,"wb");if(image) { fwrite(pixels,4,(size_t)width*height,image);fclose(image); }
    }
    observation->frames++;
    const unsigned keys[]={0x27,0x26,0x20,0x25,0x20,0x1b};
    if(observation->frames<=sizeof(keys)/sizeof(keys[0]))jn_prepared_win32_key(observation->windows,keys[observation->frames-1]);
}
static void advance(void *opaque,unsigned milliseconds) { ((Observation *)opaque)->now+=milliseconds; }
static uint64_t clock_value(void *opaque) { return ((Observation *)opaque)->now; }
int main(int argc,char **argv) {
    unsigned quota=argc>1 ? (unsigned)strtoul(argv[1],NULL,10) : 127;
    JNPreparedWin32 *startup=jn_prepared_win32_create();if(!startup)return 2;
    JNPreparedBackend backend=jn_prepared_win32_backend(startup);
    Observation observation={0};observation.windows=startup;
    observation.directory=argc>2 ? argv[2] : NULL;
    JNPreparedGDIHooks hooks={&observation,present,advance,clock_value};jn_prepared_win32_hooks(startup,&hooks);
    int status=0;JNPreparedSession *session=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,&backend,&status);
    if(!session)return 2;
    JNPreparedResult result={0};unsigned slices=0;
    do { status=jn_prepared_session_step(session,quota,&result);slices++; }
    while(status==JN_PREPARED_BUDGET && slices<100000);
    const JNPreparedImport *missing=import_for(result.stop_target);
    printf("{\"status\":%d,\"nativeInstructions\":%llu,\"interpreterInstructions\":%llu,\"apiCalls\":%llu,\"tlsCallbacksCompleted\":%u,\"initializedCriticalSections\":%u,\"executionSlices\":%u,\"stopAddress\":\"0x%llx\",\"stopTarget\":\"0x%llx\",\"missingLibrary\":\"%s\",\"missingFunction\":\"%s\",\"exited\":%u,\"exitCode\":%u,\"frames\":%u,\"frameHashes\":[",
        status,(unsigned long long)result.native_instructions,(unsigned long long)result.interpreter_instructions,
        (unsigned long long)result.api_calls,result.tls_callbacks_completed,jn_prepared_win32_critical_count(startup),slices,
        (unsigned long long)result.stop_address,(unsigned long long)result.stop_target,
        missing ? missing->library : "",missing ? missing->name : "",result.exited,result.exit_code,observation.frames);
    for(unsigned index=0;index<observation.frames && index<32;index++)printf("%s\"%016llx\"",index ? "," : "",(unsigned long long)observation.hashes[index]);
    printf("],\"boardHashes\":[");
    for(unsigned index=0;index<observation.frames && index<32;index++)printf("%s\"%016llx\"",index ? "," : "",(unsigned long long)observation.board_hashes[index]);
    printf("]}\n");
    jn_prepared_session_destroy(session);jn_prepared_win32_destroy(startup);return 0;
}
