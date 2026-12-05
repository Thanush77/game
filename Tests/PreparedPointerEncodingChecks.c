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
        do { status=jn_prepared_session_step(session,37,&result);assert(++slices<1000); }while(status==JN_PREPARED_BUDGET);
        if(result.output_bytes==16) {
            uint64_t record[2];memcpy(record,result.output,16);
            assert(record[0] && record[0]!=previous && record[1]==0x76543210);previous=record[0];
        }
        printf("%s{\"status\":%d,\"exited\":%u,\"exitCode\":%u,\"outputBytes\":%zu,\"native\":%llu,\"interpreted\":%llu,\"apiCalls\":%llu}",n ? ",":"",status,result.exited,result.exit_code,result.output_bytes,
            (unsigned long long)result.native_instructions,(unsigned long long)result.interpreter_instructions,(unsigned long long)result.api_calls);
        jn_prepared_session_destroy(session);jn_prepared_win32_destroy(windows);
    }
    puts("]}");return 0;
}
