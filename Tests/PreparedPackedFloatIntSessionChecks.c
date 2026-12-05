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
    const uint32_t input[]={0x3ff33333U,0xbff33333U,0x437f0000U,0xbf4ccccdU};
    memcpy(s->cpu.xmm[0],input,16);s->cpu.mxcsr=0x1f80;s->cpu.flags=0xed7;
    return s;
}
int main(void) {
    const unsigned offsets[]={0,4,9,14,19};
    for(unsigned n=1;n<=4;n++) {
        JNPreparedSession *s=setup();JNPreparedCPU before=s->cpu;JNPreparedResult result={0};
        assert(jn_prepared_session_step(s,n,&result)==JN_PREPARED_BUDGET);
        uint32_t expected1[4]={1,0xffffffffU,255,0};uint8_t expected0[16];memcpy(expected0,before.xmm[0],16);
        if(n>=2) { memmove(expected0,expected0+4,12);memset(expected0+12,0,4); }
        if(n>=3)memset(expected0,0,16);
        if(n>=4) { expected1[0]=255;expected1[1]=expected1[2]=expected1[3]=0; }
        assert(!memcmp(s->cpu.xmm[0],expected0,16) && !memcmp(s->cpu.xmm[1],expected1,16));
        assert(!memcmp(s->cpu.xmm[2],before.xmm[2],14*16));
        assert(!memcmp(s->cpu.reg,before.reg,sizeof(before.reg)) && s->cpu.flags==before.flags);
        assert(s->cpu.mxcsr==0x1fa0 && s->cpu.ip==jn_prepared_entry+offsets[n]);
        assert(result.native_instructions==n && !result.interpreter_instructions);
        jn_prepared_session_destroy(s);
    }
    for(unsigned which=0;which<4;which++) {
        JNPreparedSession *s=setup();unsigned expected;uint32_t old=0;
        if(which==0) {
            assert(!jn_prepared_protect_memory(&s->cpu,jn_prepared_entry,4,0x40,&old));
            uint8_t *p=jn_prepared_memory(&s->cpu,jn_prepared_entry,1,1);assert(p);*p^=1;
            expected=JN_PREPARED_CODE_CHANGED;
        } else if(which==1) {
            assert(!jn_prepared_protect_memory(&s->cpu,jn_prepared_entry,4,2,&old));expected=JN_PREPARED_ACCESS;
        } else if(which==2) { s->cpu.mxcsr=0xf80;expected=JN_PREPARED_UNSUPPORTED; }
        else expected=JN_PREPARED_BUDGET;
        JNPreparedCPU before=s->cpu;JNPreparedResult result={0};
        if(which==3) { assert(!jn_prepared_execute(&s->cpu));result=s->result; }
        else assert(jn_prepared_session_step(s,1,&result)==(int)expected);
        assert(result.status==expected && !result.native_instructions && !result.interpreter_instructions);
        assert(!memcmp(s->cpu.reg,before.reg,sizeof(before.reg)) && !memcmp(s->cpu.xmm,before.xmm,sizeof(before.xmm)));
        assert(s->cpu.ip==before.ip && s->cpu.flags==before.flags && s->cpu.mxcsr==before.mxcsr);
        jn_prepared_session_destroy(s);
    }
    puts("{\"realCoreCases\":8,\"generatedBudgetAndGuards\":true,\"gameplay\":false}");
}
