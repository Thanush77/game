#include "PreparedWin32.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <time.h>
static uint64_t ticks(void) {
    struct timespec now;assert(!clock_gettime(CLOCK_MONOTONIC,&now));
    return (uint64_t)now.tv_sec*1000000000+(uint64_t)now.tv_nsec;
}
int main(void) {
    uint64_t previous_process=0,previous_thread=0;
    printf("{\"sessions\":[");
    for(unsigned i=0;i<2;i++) {
        JNPreparedWin32 *windows=jn_prepared_win32_create();assert(windows);
        assert(jn_prepared_win32_program(windows,"startup-services.exe"));
        JNPreparedBackend backend=jn_prepared_win32_backend(windows);int status;
        JNPreparedSession *session=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,&backend,&status);assert(session);
        uint64_t begin=ticks();JNPreparedResult result={0};unsigned slices=0;
        do { status=jn_prepared_session_step(session,7,&result);assert(++slices<4096); }while(status==JN_PREPARED_BUDGET);
        uint64_t end=ticks(),record[7]={0};
        if(result.output_bytes==sizeof(record)) {
            memcpy(record,result.output,sizeof(record));
            assert(status==0 && result.exited && result.exit_code==0 && !result.interpreter_instructions);
            assert(record[0] && record[1] && record[0]<=UINT32_MAX && record[1]<=UINT32_MAX && record[0]!=record[1]);
            assert(record[0]==record[2] && record[1]==record[3] && record[4]==1000000000);
            assert(begin<=record[5] && record[5]<=record[6] && record[6]<=end);
            assert(record[0]!=previous_process && record[1]!=previous_thread);
            previous_process=record[0];previous_thread=record[1];
        }
        printf("%s{\"status\":%d,\"exitCode\":%u,\"exited\":%u,\"interpreted\":%llu,\"outputBytes\":%zu,\"stopAddress\":\"0x%llx\",\"stopTarget\":\"0x%llx\",\"values\":[",
            i ? ",":"",status,result.exit_code,result.exited,(unsigned long long)result.interpreter_instructions,result.output_bytes,
            (unsigned long long)result.stop_address,(unsigned long long)result.stop_target);
        for(unsigned n=0;n<7;n++)printf("%s%llu",n ? ",":"",(unsigned long long)record[n]);
        printf("]}");jn_prepared_session_destroy(session);jn_prepared_win32_destroy(windows);
    }
    puts("]}");return 0;
}
