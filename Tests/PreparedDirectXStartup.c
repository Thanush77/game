#include "PreparedWin32.h"
#include "PreparedBackendRouter.h"
#include "PreparedAddressSpace.h"
#include <stdio.h>

int main(void) {
    JNPreparedWin32 *windows=jn_prepared_win32_create();if(!windows)return 2;
    if(!jn_prepared_win32_program(windows,"pong.exe"))return 2;
    JNPreparedBackendRoute route={0};route.backend=jn_prepared_win32_backend(windows);
    route.range_count=1;route.ranges[0]=(JNPreparedBackendRange){JN_PREPARED_HEAP_BASE,JN_PREPARED_HEAP_BYTES};
    JNPreparedBackendRouter *router=jn_prepared_backend_router_create(&route,1);if(!router)return 3;
    JNPreparedBackend backend=jn_prepared_backend_router_backend(router);
    int status=0;JNPreparedSession *session=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,&backend,&status);
    if(!session)return 4;
    JNPreparedResult result={0};unsigned slices=0;
    do { status=jn_prepared_session_step(session,1024,&result);slices++; }
    while(status==JN_PREPARED_BUDGET && slices<10000);
    const JNPreparedImport *missing=NULL;
    for(size_t index=0;index<jn_prepared_import_count;index++)if(result.stop_target==UINT64_C(0x7fff00000000)+jn_prepared_imports[index].function)missing=jn_prepared_imports+index;
    printf("{\"status\":%d,\"nativeInstructions\":%llu,\"interpreterInstructions\":%llu,\"apiCalls\":%llu,\"tlsCallbacksCompleted\":%u,\"slices\":%u,\"stopAddress\":\"0x%llx\",\"stopTarget\":\"0x%llx\",\"missingLibrary\":\"%s\",\"missingFunction\":\"%s\",\"exited\":%u,\"exitCode\":%u}\n",
        status,(unsigned long long)result.native_instructions,(unsigned long long)result.interpreter_instructions,
        (unsigned long long)result.api_calls,result.tls_callbacks_completed,slices,(unsigned long long)result.stop_address,
        (unsigned long long)result.stop_target,missing ? missing->library : "",missing ? missing->name : "",result.exited,result.exit_code);
    jn_prepared_session_destroy(session);jn_prepared_backend_router_destroy(router);jn_prepared_win32_destroy(windows);return 0;
}
