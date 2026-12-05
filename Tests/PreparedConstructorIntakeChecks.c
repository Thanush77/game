#include "../jsnow/Windows/PreparedPE.c"
#include "PreparedConstructorIntake.h"
#include <assert.h>

static void unchanged(JNPreparedSession *session,const JNConstructorRead *reads,size_t count,int accepted) {
    JNPreparedCPU before=session->cpu;JNPreparedResult result=session->result;
    JNPreparedGuestSnapshot first={0},last={0};
    assert(jn_prepared_session_inspect(session,&first));
    printf("{\"ownedFixture\":true");
    assert(jn_constructor_intake_print(&session->cpu,reads,count)==accepted);
    printf("}\n");
    assert(!memcmp(&before,&session->cpu,sizeof(before)));
    assert(!memcmp(&result,&session->result,sizeof(result)));
    assert(jn_prepared_session_inspect(session,&last) && !memcmp(&first,&last,sizeof(first)));
}
int main(void) {
    int status=0;JNPreparedSession *session=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,NULL,&status);
    assert(session && !status);
    memset(session->cpu.xmm,0x9b,sizeof(session->cpu.xmm));session->cpu.flags=0xed7;
    JNConstructorRead reads[129];
    for(unsigned i=0;i<129;i++)reads[i]=(JNConstructorRead){i%4==0 ? TEST_CODE:i%4==1 ? TEST_DATA:i%4==2 ? 0:jn_prepared_base+0x600,i%4==3 ? 1:32};
    unchanged(session,reads,116,1);
    uint32_t old=0;
    assert(!jn_prepared_protect_memory(&session->cpu,TEST_CODE,32,1,&old));
    unchanged(session,reads,116,1); /* Denied code reads remain explicit, not patched. */
    assert(!jn_prepared_protect_memory(&session->cpu,TEST_CODE,32,2,&old));
    unchanged(session,reads,128,1); /* Reads never restore execute permission. */
    JNPreparedMemoryRegion q={0};assert(jn_prepared_query_memory(&session->cpu,TEST_CODE,&q) && q.protection==2);
    unchanged(session,reads,0,0);unchanged(session,reads,129,0);unchanged(session,NULL,1,0);
    reads[115].bytes=4097;unchanged(session,reads,116,0);
    reads[115].bytes=0;unchanged(session,reads,116,0);
    assert(!jn_constructor_intake_print(NULL,reads,1));
    for(unsigned i=0;i<128;i++)reads[i]=(JNConstructorRead){TEST_CODE,4096};
    unchanged(session,reads,128,1); /* Exact512KiB requests, unreadable section tails. */
    printf("{\"ownedBatchCases\":9,\"invalidNullCPURejected\":true,\"wholeCpuResultAndSnapshotUnchanged\":true,\"readOnlyPermissionRetained\":true,\"gameExecuted\":false}\n");
    jn_prepared_session_destroy(session);return 0;
}
