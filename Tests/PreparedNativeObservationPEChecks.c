#include "PreparedWin32.h"
#include "PreparedStartupObserver.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
int main(void) {
    printf("{\"sessions\":[");
    for(unsigned observed=0;observed<2;observed++) {
        JNPreparedWin32 *windows=jn_prepared_win32_create();assert(windows);
        JNStartupObserver *observer=calloc(1,sizeof(*observer));assert(observer);
        JNPreparedBackend backend=jn_prepared_win32_backend(windows);
        if(observed)backend=jn_startup_observer_backend(observer,backend);
        int status=0;JNPreparedSession *session=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,&backend,&status);assert(session);
        JNPreparedResult result={0};unsigned slices=0;
        do { status=jn_prepared_session_step(session,1000,&result);assert(++slices<1000); }while(status==JN_PREPARED_BUDGET);
        printf("%s{\"observed\":%s,\"status\":%d,\"exited\":%u,\"exitCode\":%u,\"native\":%llu,\"interpreted\":%llu,\"apiCalls\":%llu,\"stopAddress\":\"0x%llx\",\"stopTarget\":\"0x%llx\"",
               observed ? ",":"",observed ? "true":"false",status,result.exited,result.exit_code,
               (unsigned long long)result.native_instructions,(unsigned long long)result.interpreter_instructions,
               (unsigned long long)result.api_calls,(unsigned long long)result.stop_address,(unsigned long long)result.stop_target);
        if(observed)jn_startup_observer_print_calls(observer);
        putchar('}');jn_prepared_session_destroy(session);jn_prepared_win32_destroy(windows);free(observer);
    }
    puts("]}");return 0;
}
