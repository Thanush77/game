#include "../jsnow/Windows/PreparedPE.c"
#include "PreparedTerminalImageObservation.h"
#include <assert.h>

static unsigned checks;
static void capture(JNPreparedSession *session,uint64_t address,size_t bytes,
                    int accepted,int readable) {
    JNPreparedCPU before=session->cpu;JNPreparedResult result=session->result;
    JNPreparedGuestSnapshot first={0},last={0};
    assert(jn_prepared_session_inspect(session,&first));
    JNTerminalImageObservation observed;
    assert(jn_terminal_image_capture(&session->cpu,address,bytes,&observed)==accepted);
    assert(observed.address==address && observed.bytes==bytes && observed.readable==(unsigned)readable);
    assert(!memcmp(&before,&session->cpu,sizeof(before)) && !memcmp(&result,&session->result,sizeof(result)));
    assert(jn_prepared_session_inspect(session,&last) && !memcmp(&first,&last,sizeof(first)));
    if(readable) {
        const uint8_t *expected=jn_prepared_memory(&session->cpu,address,bytes,0);
        assert(expected && !memcmp(expected,observed.data,bytes));
        /* Snapshot owns its bytes: later source changes cannot alter it. */
        if(address==TEST_DATA) {
            uint8_t *data=jn_prepared_memory(&session->cpu,address,1,1);assert(data);
            uint8_t old=*data;*data^=0xff;assert(observed.data[0]==old);*data=old;
        }
    } else {
        uint8_t zero[JN_TERMINAL_IMAGE_BYTES]={0};assert(!memcmp(observed.data,zero,sizeof(zero)));
    }
    checks++;
}
int main(void) {
    int status;JNPreparedSession *session=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,NULL,&status);
    assert(session && !status);
    for(unsigned i=0;i<16;i++)if(i!=4)session->cpu.reg[i]=UINT64_C(0x1234567887654000)+i;
    memset(session->cpu.xmm,0x9b,sizeof(session->cpu.xmm));session->cpu.flags=0xed7;
    capture(session,TEST_CODE,32,1,1);capture(session,TEST_DATA,32,1,1);
    capture(session,TEST_CODE,4096,1,0); /* Exact section ends remain enforced. */
    capture(session,jn_prepared_base+0x600,1,1,0); /* Reserved gap, not a mapped section. */
    capture(session,0,1,0,0);capture(session,UINT64_MAX-15,32,0,0);
    capture(session,JN_PREPARED_STACK_BASE,32,0,0);
    capture(session,jn_prepared_base+jn_prepared_image_size,1,0,0);
    capture(session,jn_prepared_base+jn_prepared_image_size-1,2,0,0);
    capture(session,TEST_CODE,0,0,0);capture(session,TEST_CODE,4097,0,0);
    JNTerminalImageObservation observed;assert(!jn_terminal_image_capture(NULL,TEST_CODE,1,&observed));checks++;
    assert(!jn_terminal_image_capture(&session->cpu,TEST_CODE,1,NULL));checks++;
    uint32_t old;
    assert(!jn_prepared_protect_memory(&session->cpu,TEST_CODE,32,1,&old));
    capture(session,TEST_CODE,32,1,0);
    assert(!jn_prepared_protect_memory(&session->cpu,TEST_CODE,32,2,&old));
    capture(session,TEST_CODE,32,1,1); /* No execute permission is added to read. */
    jn_terminal_image_print(&observed);putchar('\n');
    jn_prepared_session_destroy(session);
    printf("{\"cases\":%u,\"wholeCpuResultAndSnapshotUnchanged\":true,\"gameExecuted\":false}\n",checks);
}
