#include "../jsnow/Windows/PreparedPE.c"
#include <assert.h>
#include <stdio.h>
#include <string.h>

static JNPreparedSession *setup(void) {
    int status=0;
    JNPreparedSession *s=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,NULL,&status);
    assert(s && !status);
    for(unsigned r=0;r<16;r++) {
        if(r!=4)s->cpu.reg[r]=UINT64_C(0x112238700000)+r;
        memset(s->cpu.xmm[r],(int)(r+0x21),16);
    }
    const uint32_t input[]={0x40000000U,0x40800000U,0x80000000U,0};
    memcpy(s->cpu.xmm[0],input,16);s->cpu.mxcsr=0x1f85;s->cpu.flags=0xed7;
    return s;
}
int main(void) {
    unsigned cases=0;
    JNPreparedSession *s=setup();JNPreparedCPU before=s->cpu;JNPreparedResult result={0};
    assert(jn_prepared_session_step(s,1,&result)==JN_PREPARED_BUDGET);
    const uint32_t words[4]={0x3fb504f3U,0x40000000U,0x80000000U,0};
    JNPreparedCPU expected=before;memcpy(expected.xmm[1],words,16);
    expected.mxcsr|=32U;expected.ip=jn_prepared_entry+3;
    assert(!memcmp(&s->cpu,&expected,sizeof(expected)));
    assert(result.native_instructions==1 && !result.interpreter_instructions && !result.exited);
    jn_prepared_session_destroy(s);cases++;
    for(unsigned which=0;which<9;which++) {
        s=setup();unsigned status;uint32_t old=0;
        if(which==0) {
            assert(!jn_prepared_protect_memory(&s->cpu,s->cpu.ip,3,0x40,&old));
            uint8_t *p=jn_prepared_memory(&s->cpu,s->cpu.ip+2,1,1);assert(p);*p^=1;
            status=JN_PREPARED_CODE_CHANGED;
        } else if(which==1) {
            assert(!jn_prepared_protect_memory(&s->cpu,s->cpu.ip,3,2,&old));status=JN_PREPARED_ACCESS;
        } else if(which==2) { s->cpu.mxcsr=0xf80;status=JN_PREPARED_UNSUPPORTED; }
        else if(which<8) {
            const uint32_t invalid[]={1,0xbf800000U,0x7f800000U,0x7fc00000U,0x7f800001U};
            memcpy(s->cpu.xmm[0]+12,&invalid[which-3],4);status=JN_PREPARED_UNSUPPORTED;
        } else status=JN_PREPARED_BUDGET;
        before=s->cpu;memset(&result,0,sizeof(result));
        if(which==8) { assert(!jn_prepared_execute(&s->cpu));result=s->result; }
        else assert(jn_prepared_session_step(s,1,&result)==(int)status);
        assert(result.status==status && !result.native_instructions && !result.interpreter_instructions && !result.exited);
        assert(!memcmp(&s->cpu,&before,sizeof(before)));
        jn_prepared_session_destroy(s);cases++;
    }
    printf("{\"realCoreCases\":%u,\"generatedBudgetAndGuards\":true,\"lateLaneAtomicity\":true,\"gameplay\":false}\n",cases);
}
