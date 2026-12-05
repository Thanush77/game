/* Generated conversion through the real frozen core; no original GTA bytes. */
#include "../jsnow/Windows/PreparedPE.c"
#include <assert.h>
#include <stdio.h>
#include <string.h>

static JNPreparedSession *setup(void) {
    int status=0;
    JNPreparedSession *s=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,NULL,&status);
    assert(s && !status);
    for(unsigned i=0;i<16;i++) {
        if(i!=4)s->cpu.reg[i]=UINT64_C(0x92147ec300001000)+i;
        memset(s->cpu.xmm[i],(int)(i+0x63),16);
    }
    const uint32_t input[4]={0x1000001,0x1000003,0x7fffffff,0x80000000U};
    memcpy(s->cpu.xmm[0],input,16);s->cpu.flags=0xed7;s->cpu.mxcsr=0x1f80;
    return s;
}

int main(void) {
    JNPreparedSession *s=setup();JNPreparedCPU before=s->cpu;JNPreparedResult result={0};
    assert(jn_prepared_session_step(s,1,&result)==JN_PREPARED_BUDGET);
    const uint32_t expected[4]={0x4b800000,0x4b800002,0x4f000000,0xcf000000U};
    assert(!memcmp(s->cpu.xmm[0],expected,16) && s->cpu.mxcsr==0x1fa0);
    assert(!memcmp(s->cpu.reg,before.reg,sizeof(before.reg)) && s->cpu.flags==before.flags);
    assert(!memcmp(s->cpu.xmm[1],before.xmm[1],15*16));
    assert(s->cpu.ip==jn_prepared_entry+3 && result.native_instructions==1 && !result.interpreter_instructions);
    jn_prepared_session_destroy(s);
    for(unsigned mode=0;mode<4;mode++) {
        s=setup();unsigned expected_status;uint32_t old=0;
        if(mode==0) {
            assert(!jn_prepared_protect_memory(&s->cpu,jn_prepared_entry,3,0x40,&old));
            uint8_t *code=jn_prepared_memory(&s->cpu,jn_prepared_entry,1,1);assert(code);*code^=1;
            expected_status=JN_PREPARED_CODE_CHANGED;
        } else if(mode==1) {
            assert(!jn_prepared_protect_memory(&s->cpu,jn_prepared_entry,3,2,&old));expected_status=JN_PREPARED_ACCESS;
        } else if(mode==2) {
            s->cpu.mxcsr=0x0f80;expected_status=JN_PREPARED_UNSUPPORTED;
        } else expected_status=JN_PREPARED_BUDGET;
        before=s->cpu;
        if(mode==3) {
            /* Actual generated entry with the core's empty initial quota. */
            assert(!jn_prepared_execute(&s->cpu));result=s->result;assert(result.status==expected_status);
        } else assert(jn_prepared_session_step(s,1,&result)==(int)expected_status);
        assert(!memcmp(s->cpu.reg,before.reg,sizeof(before.reg)) && s->cpu.flags==before.flags && s->cpu.ip==before.ip);
        assert(!memcmp(s->cpu.xmm,before.xmm,sizeof(before.xmm)) && s->cpu.mxcsr==before.mxcsr);
        assert(!result.native_instructions && !result.interpreter_instructions && !result.exited);
        jn_prepared_session_destroy(s);
    }
    printf("{\"realCoreCases\":5,\"generatedConversionOneBudgetUnit\":true,\"staleCodeRejected\":true,"
           "\"nonExecutableRejected\":true,\"unsupportedControlRejected\":true,\"emptyQuotaRejected\":true,\"gameplay\":false}\n");
    return 0;
}
