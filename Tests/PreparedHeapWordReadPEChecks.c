#include "PreparedWin32.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
int main(int argc,char **argv) {
    assert(argc==2);unsigned enabled=(unsigned)strtoul(argv[1],NULL,10);assert(enabled<=1);
    JNPreparedWin32 *windows=jn_prepared_win32_create();assert(windows);
    assert(jn_prepared_win32_configure_heap_word_reads(windows,enabled));
    JNPreparedBackend backend=jn_prepared_win32_backend(windows);int status=0;
    JNPreparedSession *session=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,&backend,&status);assert(session);
    JNPreparedResult result={0};unsigned slices=0;
    do{status=jn_prepared_session_step(session,1000,&result);assert(++slices<1000);}while(status==JN_PREPARED_BUDGET);
    uint64_t value=0;if(result.output_bytes==8)memcpy(&value,result.output,8);
    printf("{\"status\":%d,\"exited\":%u,\"exitCode\":%u,\"outputBytes\":%zu,\"word\":\"0x%llx\",\"native\":%llu,\"interpreted\":%llu,\"apiCalls\":%llu,\"stopAddress\":\"0x%llx\"}\n",status,result.exited,result.exit_code,result.output_bytes,(unsigned long long)value,(unsigned long long)result.native_instructions,(unsigned long long)result.interpreter_instructions,(unsigned long long)result.api_calls,(unsigned long long)result.stop_address);
    jn_prepared_session_destroy(session);jn_prepared_win32_destroy(windows);
}
