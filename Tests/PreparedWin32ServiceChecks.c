#include "PreparedWin32.h"
#include <stdio.h>
int main(void) {
    JNPreparedWin32 *windows=jn_prepared_win32_create();if(!windows)return 2;
    if(!jn_prepared_win32_program(windows,"services.exe"))return 3;
    JNPreparedBackend backend=jn_prepared_win32_backend(windows);int status=0;
    JNPreparedSession *session=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,&backend,&status);
    if(!session)return 4;
    JNPreparedResult result={0};unsigned slices=0;
    do { status=jn_prepared_session_step(session,7,&result);slices++; }
    while(status==JN_PREPARED_BUDGET && slices<10000);
    const JNPreparedImport *missing=NULL;
    for(size_t i=0;i<jn_prepared_import_count;i++)if(result.stop_target==UINT64_C(0x7fff00000000)+jn_prepared_imports[i].function)missing=jn_prepared_imports+i;
    printf("{\"status\":%d,\"nativeInstructions\":%llu,\"interpreterInstructions\":%llu,\"apiCalls\":%llu,\"exited\":%u,\"exitCode\":%u,\"missingFunction\":\"%s\",\"stopAddress\":\"0x%llx\",\"stopTarget\":\"0x%llx\"}\n",
        status,(unsigned long long)result.native_instructions,(unsigned long long)result.interpreter_instructions,
        (unsigned long long)result.api_calls,result.exited,result.exit_code,missing ? missing->name : "",
        (unsigned long long)result.stop_address,(unsigned long long)result.stop_target);
    jn_prepared_session_destroy(session);jn_prepared_win32_destroy(windows);return 0;
}
