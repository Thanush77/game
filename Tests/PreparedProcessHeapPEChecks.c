#include "PreparedWin32.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
int main(void) {
    uint64_t previous=0;printf("{\"sessions\":[");
    for(unsigned n=0;n<2;n++) {
        JNPreparedWin32 *windows=jn_prepared_win32_create();assert(windows);
        JNPreparedBackend backend=jn_prepared_win32_backend(windows);int status;
        JNPreparedSession *session=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,&backend,&status);assert(session);
        JNPreparedResult result={0};unsigned slices=0;
        do { status=jn_prepared_session_step(session,1000,&result);assert(++slices<20000); }while(status==JN_PREPARED_BUDGET);
        uint64_t record[4]={0};if(result.output_bytes==sizeof(record)) {
            memcpy(record,result.output,sizeof(record));assert(record[0] && record[0]!=previous && record[1]==17 && record[2]==4097 && record[3]>8 && record[3]<80);
            previous=record[0];
        }
        printf("%s{\"status\":%d,\"exited\":%u,\"exitCode\":%u,\"outputBytes\":%zu,\"native\":%llu,\"interpreted\":%llu,\"apiCalls\":%llu,\"stopAddress\":\"0x%llx\",\"stopTarget\":\"0x%llx\",\"heapHandle\":\"0x%llx\",\"arenaExhaustionCount\":%llu}",
            n ? ",":"",status,result.exited,result.exit_code,result.output_bytes,(unsigned long long)result.native_instructions,
            (unsigned long long)result.interpreter_instructions,(unsigned long long)result.api_calls,(unsigned long long)result.stop_address,
            (unsigned long long)result.stop_target,(unsigned long long)record[0],(unsigned long long)record[3]);
        jn_prepared_session_destroy(session);jn_prepared_win32_destroy(windows);
    }
    puts("]}");return 0;
}
