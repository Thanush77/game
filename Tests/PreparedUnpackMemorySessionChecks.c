#include "../jsnow/Windows/PreparedPE.c"
#include "UnpackMemoryAddress.inc"
#include <assert.h>
#include <stdio.h>
#include <string.h>

static JNPreparedSession *setup(unsigned mode) {
    int status=0;
    JNPreparedSession *s=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,NULL,&status);
    assert(s && !status);
    for(unsigned r=0;r<16;r++) {
        if(r!=4)s->cpu.reg[r]=UINT64_C(0x112233440000)+r;
        memset(s->cpu.xmm[r],(int)(r+0x21),16);
    }
    s->cpu.mxcsr=0x1f80U|(mode&63U)|((mode&3U)<<13)|((mode&4U)?0x8040U:0);
    s->cpu.flags=0xed7;s->cpu.completed=0x91;return s;
}
int main(void) {
    unsigned cases=0;
    for(unsigned mode=0;mode<8;mode++) {
        JNPreparedSession *s=setup(mode);JNPreparedCPU expected=s->cpu;JNPreparedResult result={0};
        const uint8_t *source=jn_prepared_memory(&s->cpu,UNPACK_MEMORY_DATA_ADDR,16,0);assert(source);
        uint8_t before[16],output[16];memcpy(before,source,16);
        memcpy(output,expected.xmm[2],4);memcpy(output+4,before,4);
        memcpy(output+8,expected.xmm[2]+4,4);memcpy(output+12,before+4,4);
        memcpy(expected.xmm[2],output,16);expected.ip=jn_prepared_entry+7;
        assert(jn_prepared_session_step(s,1,&result)==JN_PREPARED_BUDGET);
        assert(!memcmp(&s->cpu,&expected,sizeof(expected)) && !memcmp(source,before,16));
        assert(result.native_instructions==1 && !result.interpreter_instructions && !result.exited);
        jn_prepared_session_destroy(s);cases++;
    }
    for(unsigned which=0;which<4;which++) {
        JNPreparedSession *s=setup(0);uint32_t old=0;unsigned expected;
        if(which==0) {
            assert(!jn_prepared_protect_memory(&s->cpu,s->cpu.ip,7,0x40,&old));
            uint8_t *p=jn_prepared_memory(&s->cpu,s->cpu.ip+6,1,1);assert(p);*p^=1;
            expected=JN_PREPARED_CODE_CHANGED;
        } else if(which==1) {
            assert(!jn_prepared_protect_memory(&s->cpu,s->cpu.ip,7,2,&old));expected=JN_PREPARED_ACCESS;
        } else if(which==2) {
            assert(!jn_prepared_protect_memory(&s->cpu,UNPACK_MEMORY_DATA_ADDR,16,1,&old));
            expected=JN_PREPARED_ACCESS;
        } else expected=JN_PREPARED_BUDGET;
        JNPreparedCPU before=s->cpu;JNPreparedResult result={0};
        if(which==3) { assert(!jn_prepared_execute(&s->cpu));result=s->result; }
        else assert(jn_prepared_session_step(s,1,&result)==(int)expected);
        assert(result.status==expected && !result.native_instructions && !result.interpreter_instructions);
        assert(!memcmp(&s->cpu,&before,sizeof(before)));
        jn_prepared_session_destroy(s);cases++;
    }
    printf("{\"realCoreCases\":%u,\"memoryPermissionsAndInstructionGuards\":true,"
           "\"nondefaultFPControlsPreserved\":true,\"gameplay\":false}\n",cases);
}
