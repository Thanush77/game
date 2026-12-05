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
    const uint64_t input[]={UINT64_C(0x3ff8000007784b2d),0};
    memcpy(s->cpu.xmm[2],input,16);s->cpu.mxcsr=0x1f80;s->cpu.flags=0xed7;
    return s;
}

int main(void) {
    unsigned cases=0;
    for(unsigned n=1;n<=2;n++) {
        JNPreparedSession *s=setup();JNPreparedCPU before=s->cpu;JNPreparedResult result={0};
        assert(jn_prepared_session_step(s,n,&result)==JN_PREPARED_BUDGET);
        const uint32_t words[4]={1,0,0,0};const uint64_t doubles[2]={UINT64_C(0x3ff0000000000000),0};
        JNPreparedCPU expected=before;memcpy(expected.xmm[0],words,16);
        if(n==2)memcpy(expected.xmm[2],doubles,16);
        expected.mxcsr|=32U;expected.ip=jn_prepared_entry+4*n;
        assert(!memcmp(&s->cpu,&expected,sizeof(expected)));
        assert(result.native_instructions==n && !result.interpreter_instructions && !result.exited);
        jn_prepared_session_destroy(s);cases++;
    }
    for(unsigned site=0;site<2;site++)for(unsigned which=0;which<4;which++) {
        JNPreparedSession *s=setup();s->cpu.ip=jn_prepared_entry+4*site;
        unsigned expected;uint32_t old=0;
        if(which==0) {
            assert(!jn_prepared_protect_memory(&s->cpu,s->cpu.ip,4,0x40,&old));
            uint8_t *p=jn_prepared_memory(&s->cpu,s->cpu.ip+3,1,1);assert(p);*p^=1;
            expected=JN_PREPARED_CODE_CHANGED;
        } else if(which==1) {
            assert(!jn_prepared_protect_memory(&s->cpu,s->cpu.ip,4,2,&old));expected=JN_PREPARED_ACCESS;
        } else if(which==2) { s->cpu.mxcsr=0xf80;expected=JN_PREPARED_UNSUPPORTED; }
        else expected=JN_PREPARED_BUDGET;
        JNPreparedCPU before=s->cpu;JNPreparedResult result={0};
        if(which==3) { assert(!jn_prepared_execute(&s->cpu));result=s->result; }
        else assert(jn_prepared_session_step(s,1,&result)==(int)expected);
        assert(result.status==expected && !result.native_instructions && !result.interpreter_instructions && !result.exited);
        assert(!memcmp(&s->cpu,&before,sizeof(before)));
        jn_prepared_session_destroy(s);cases++;
    }
    printf("{\"realCoreCases\":%u,\"generatedBudgetAndGuards\":true,\"bothForms\":true,\"gameplay\":false}\n",cases);
}
