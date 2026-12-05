#include "../jsnow/Windows/PreparedPE.c"
#include "../jsnow/Windows/PreparedWin32.c"
#include <assert.h>
#include <stdio.h>
#include "GtaTextObservation.h"
int main(void) {
    JNPreparedWin32 *owner=jn_prepared_win32_create();assert(owner);
    JNPreparedBackend backend=jn_prepared_win32_backend(owner);int status;
    JNPreparedSession *s=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,&backend,&status);assert(s&&!status);
    uint64_t a=UINT64_C(0x1020304050607080),b=UINT64_C(0x8877665544332211);
    uint8_t *p=jn_prepared_memory(&s->cpu,UINT64_C(0x7000feb8),8,1);assert(p);memcpy(p,&a,8);
    p=jn_prepared_memory(&s->cpu,UINT64_C(0x7000fe60),8,1);assert(p);memcpy(p,&b,8);
    uint8_t stack[512];p=jn_prepared_memory(&s->cpu,UINT64_C(0x7000fe00),512,0);assert(p);memcpy(stack,p,512);
    JNPreparedCPU before=s->cpu;printf("{\"validSession\":{\"probe\":true");jn_gta_text_observe(&s->cpu);printf("},\"nullCpu\":{\"probe\":true");jn_gta_text_observe(NULL);printf("}}");
    assert(!memcmp(&before,&s->cpu,sizeof(before))&&!memcmp(stack,p,512));
    jn_prepared_session_destroy(s);jn_prepared_win32_destroy(owner);
}
