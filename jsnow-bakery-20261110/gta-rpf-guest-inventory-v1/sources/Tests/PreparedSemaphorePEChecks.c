#include "PreparedWin32.h"
#include <assert.h>
#include <stdio.h>
int main(void) {
    printf("{\"sessions\":[");
    for(unsigned n=0;n<2;n++) {
        JNPreparedWin32 *windows=jn_prepared_win32_create();assert(windows);
        JNPreparedBackend backend=jn_prepared_win32_backend(windows);int status=0;
        JNPreparedSession *session=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,&backend,&status);assert(session);
        JNPreparedResult result={0};unsigned slices=0;
        do { status=jn_prepared_session_step(session,1000,&result);assert(++slices<2000); }while(status==JN_PREPARED_BUDGET);
        printf("%s{\"status\":%d,\"exited\":%u,\"exitCode\":%u,\"outputBytes\":%zu,\"native\":%llu,\"interpreted\":%llu,\"apiCalls\":%llu,\"stopAddress\":\"0x%llx\",\"stopTarget\":\"0x%llx\"}",
               n ? ",":"",status,result.exited,result.exit_code,result.output_bytes,
               (unsigned long long)result.native_instructions,(unsigned long long)result.interpreter_instructions,
               (unsigned long long)result.api_calls,(unsigned long long)result.stop_address,(unsigned long long)result.stop_target);
        jn_prepared_session_destroy(session);jn_prepared_win32_destroy(windows);
    }
    puts("]}");return 0;
}
