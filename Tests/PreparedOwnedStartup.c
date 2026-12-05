#include "PreparedWin32.h"
#include "PreparedBackendRouter.h"
#include "PreparedAddressSpace.h"
#include "PreparedStartupObserver.h"
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
#include <errno.h>

/* Observe the original PE's prepared startup, never a replacement gameplay loop.
 * Guest accesses/imports remain inside PreparedPE/Win32's checked service model.
 * A hard process deadline in the builder also bounds blocking service calls. */
int main(int argc,char **argv) {
    if(argc!=3 && argc!=4 && argc!=5 && argc!=7)return 2;
    uint64_t stop_rva=0;
    unsigned seconds=0,followup=0;
    if(argc>=5) {
        char *end=NULL;errno=0;stop_rva=strtoull(argv[4],&end,10);
        if(errno || end==argv[4] || *end || stop_rva>=jn_prepared_image_size)return 2;
        jn_startup_observer_stop_at(jn_prepared_base+stop_rva);
    }
    if(argc==7) {
        char *end=NULL;unsigned long value=strtoul(argv[5],&end,10);
        if(end==argv[5] || *end || !value || value>900)return 2;seconds=(unsigned)value;
        value=strtoul(argv[6],&end,10);
        if(end==argv[6] || *end || value>1000000)return 2;followup=(unsigned)value;
    }
    uint64_t watch_rva=0;
    if(argc>=4) {
        char *end=NULL;errno=0;watch_rva=strtoull(argv[3],&end,10);
        if(errno || end==argv[3] || *end || watch_rva>=jn_prepared_image_size)return 2;
    }
    unsigned long parsed=strtoul(argv[2],NULL,10);
    if(!parsed || parsed>(argc>=5 ? 1600000000UL:64000000UL))return 2;
    JNPreparedWin32 *windows=jn_prepared_win32_create();if(!windows)return 3;
    if(!jn_prepared_win32_program(windows,argv[1]))return 3;
    JNPreparedBackendRoute route={0};route.backend=jn_prepared_win32_backend(windows);
    route.range_count=1;route.ranges[0]=(JNPreparedBackendRange){JN_PREPARED_HEAP_BASE,JN_PREPARED_HEAP_BYTES};
    JNPreparedBackendRouter *router=jn_prepared_backend_router_create(&route,1);if(!router)return 4;
    JNStartupObserver *observer=calloc(1,sizeof(*observer));if(!observer)return 8;
    JNPreparedBackend backend=jn_startup_observer_backend(observer,jn_prepared_backend_router_backend(router));
    if(argc>=4)observer->watch_address=jn_prepared_base+watch_rva;
    int status=0;JNPreparedSession *session=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,&backend,&status);
    if(!session)return 5;
    JNPreparedResult result={0};unsigned slices=0,sample_count=0;uint64_t previous=0;
    unsigned stride=(unsigned)(parsed/1024/32);if(stride<32)stride=32;
    struct { uint64_t instructions,api_calls;JNPreparedGuestSnapshot guest;JNStartupMemory memory; } samples[48];
    JNPreparedGuestSnapshot last={0};
    struct timespec started;clock_gettime(CLOCK_MONOTONIC,&started);
    int timed_out=0,target_hit=0;uint64_t target_instructions=0;
    do {
        unsigned remaining=(unsigned)(parsed-previous),quota=remaining<1024 ? remaining:1024;
        if(target_hit && followup && target_instructions+followup-previous<quota)quota=(unsigned)(target_instructions+followup-previous);
        status=jn_prepared_session_step(session,quota,&result);slices++;
        if(result.native_instructions<previous || result.native_instructions>parsed)return 6;
        previous=result.native_instructions;
        if(!jn_prepared_session_inspect(session,&last))return 7;
        if((slices<=8 || !(slices%stride) || status!=JN_PREPARED_BUDGET || previous==parsed || jn_startup_observer_target_reached()) && sample_count<48) {
            samples[sample_count].instructions=previous;samples[sample_count].api_calls=result.api_calls;
            samples[sample_count].guest=last;jn_startup_observer_memory(observer,&last,&samples[sample_count].memory);sample_count++;
            if(argc>=5) {
                fprintf(stderr,"JSNOW_SCAN_PROGRESS instructions=%llu ip=0x%llx api_calls=%llu target=%d\n",
                    (unsigned long long)previous,(unsigned long long)last.ip,(unsigned long long)result.api_calls,jn_startup_observer_target_reached());
                fflush(stderr);
            }
        }
        if(jn_startup_observer_target_reached()) {
            target_hit=1;target_instructions=previous;
            if(followup)jn_startup_observer_stop_at(0);else break;
        }
        if(target_hit && previous-target_instructions>=followup)break;
        if(seconds) {
            struct timespec now;clock_gettime(CLOCK_MONOTONIC,&now);
            if(now.tv_sec-started.tv_sec>=seconds) { timed_out=1;break; }
        }
    } while(status==JN_PREPARED_BUDGET && previous<parsed);
    if(sample_count<48 && (!sample_count || samples[sample_count-1].instructions!=previous)) {
        samples[sample_count].instructions=previous;samples[sample_count].api_calls=result.api_calls;
        samples[sample_count].guest=last;jn_startup_observer_memory(observer,&last,&samples[sample_count].memory);sample_count++;
    }
    const JNPreparedImport *missing=NULL;
    for(size_t index=0;index<jn_prepared_import_count;index++)
        if(result.stop_target==UINT64_C(0x7fff00000000)+jn_prepared_imports[index].function)missing=jn_prepared_imports+index;
    printf("{\"status\":%d,\"nativeInstructions\":%llu,\"interpreterInstructions\":%llu,\"apiCalls\":%llu,\"slices\":%u,\"stopAddress\":\"0x%llx\",\"stopTarget\":\"0x%llx\",\"missingLibrary\":\"%s\",\"missingFunction\":\"%s\",\"exited\":%u,\"exitCode\":%u,\"instructionCeiling\":%lu,\"resumeAddress\":\"0x%llx\",\"sliceSamples\":[",
        status,(unsigned long long)result.native_instructions,(unsigned long long)result.interpreter_instructions,
        (unsigned long long)result.api_calls,slices,(unsigned long long)result.stop_address,(unsigned long long)result.stop_target,
        missing ? missing->library:"",missing ? missing->name:"",result.exited,result.exit_code,parsed,(unsigned long long)last.ip);
    for(unsigned index=0;index<sample_count;index++) {
        printf("%s{\"instructions\":%llu,\"apiCalls\":%llu,\"ip\":\"0x%llx\",\"registers\":[",index ? ",":"",
            (unsigned long long)samples[index].instructions,(unsigned long long)samples[index].api_calls,(unsigned long long)samples[index].guest.ip);
        for(unsigned reg=0;reg<16;reg++)printf("%s\"0x%llx\"",reg ? ",":"",(unsigned long long)samples[index].guest.reg[reg]);
        printf("]");jn_startup_observer_print_memory(&samples[index].memory);printf("}");
    }
    printf("]");jn_startup_observer_print_calls(observer);
    printf(",\"observationTargetReached\":%s,\"observationStopRVA\":\"0x%llx\",\"targetInstructions\":%llu,\"followupInstructionLimit\":%u,\"observationWallLimitReached\":%s}\n",target_hit ? "true":"false",(unsigned long long)stop_rva,(unsigned long long)target_instructions,followup,timed_out ? "true":"false");
    jn_prepared_session_destroy(session);free(observer);jn_prepared_backend_router_destroy(router);jn_prepared_win32_destroy(windows);return 0;
}
