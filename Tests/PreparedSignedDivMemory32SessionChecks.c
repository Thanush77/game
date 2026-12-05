/* Owned PE through the actual unchanged frozen core and generated dispatcher.
 * No original title executes here. #DE is an explicit unsupported boundary. */
#include "../jsnow/Windows/PreparedPE.c"
#include "SignedDivMemory32Address.inc"
#include <assert.h>
#include <stdio.h>
#include <string.h>

static JNPreparedSession *setup(uint32_t high,uint32_t low,uint32_t divisor) {
    int status=0;
    JNPreparedSession *s=jn_prepared_session_create(jn_prepared_original,jn_prepared_original_size,NULL,&status);
    assert(s && !status);
    for(unsigned r=0;r<16;r++) {
        if(r!=4)s->cpu.reg[r]=UINT64_C(0x112233440000)+r;
        memset(s->cpu.xmm[r],(int)(r+0x21),16);
    }
    s->cpu.reg[0]=UINT64_C(0xaabbccdd00000000)|low;
    s->cpu.reg[2]=UINT64_C(0x1234567800000000)|high;
    s->cpu.reg[3]=SIGNED_DIV_MEMORY_DATA_ADDR-36;
    s->cpu.mxcsr=0xffe1;s->cpu.x87_control=0x37f;s->cpu.flags=0xed7;s->cpu.completed=0x91;
    uint8_t *source=jn_prepared_memory(&s->cpu,SIGNED_DIV_MEMORY_DATA_ADDR,4,1);assert(source);
    memcpy(source,&divisor,4);return s;
}
static void valid(JNPreparedSession *s,uint32_t q,uint32_t r) {
    JNPreparedCPU expected=s->cpu;expected.reg[0]=q;expected.reg[2]=r;expected.ip+=3;
    uint64_t address=s->cpu.reg[3]+36;
    const uint8_t *source=jn_prepared_memory(&s->cpu,address,4,0);assert(source);
    uint8_t before[4];memcpy(before,source,4);JNPreparedResult result={0};
    assert(jn_prepared_session_step(s,1,&result)==JN_PREPARED_BUDGET);
    assert(!memcmp(&s->cpu,&expected,sizeof(expected)) && !memcmp(source,before,4));
    assert(result.native_instructions==1 && !result.interpreter_instructions && !result.exited);
    jn_prepared_session_destroy(s);
}
static void rejected(JNPreparedSession *s,unsigned expected,int direct) {
    JNPreparedCPU before=s->cpu;JNPreparedResult result={0};
    if(direct) { assert(!jn_prepared_execute(&s->cpu));result=s->result; }
    else assert(jn_prepared_session_step(s,1,&result)==(int)expected);
    assert(result.status==expected && !result.native_instructions && !result.interpreter_instructions);
    assert(!memcmp(&s->cpu,&before,sizeof(before)));
    if(expected!=JN_PREPARED_BUDGET) {
        JNPreparedResult terminal=result;
        assert(jn_prepared_session_step(s,1,&result)==(int)expected);
        assert(!memcmp(&result,&terminal,sizeof(result)) && !memcmp(&s->cpu,&before,sizeof(before)));
    }
    jn_prepared_session_destroy(s);
}
int main(void) {
    unsigned cases=0;
    const struct { uint32_t high,low,divisor,q,r; } inputs[]={
        {0,100,7,14,2},
        {UINT32_MAX,(uint32_t)-100,7,(uint32_t)-14,(uint32_t)-2},
        {UINT32_MAX,(uint32_t)-100,(uint32_t)-7,14,(uint32_t)-2},
        {0,100,(uint32_t)-7,(uint32_t)-14,2},
        {UINT32_MAX,0x80000000U,1,0x80000000U,0},
        {UINT32_MAX,(uint32_t)-100,0x80000000U,0,(uint32_t)-100},
        {0x40000000U,0,0x80000000U,0x80000000U,0},
        {0,0,UINT32_MAX,0,0},
    };
    for(unsigned n=0;n<sizeof(inputs)/sizeof(*inputs);n++) {
        valid(setup(inputs[n].high,inputs[n].low,inputs[n].divisor),inputs[n].q,inputs[n].r);cases++;
    }
    JNPreparedSession *s=setup(0,100,7);uint32_t old;
    assert(!jn_prepared_protect_memory(&s->cpu,SIGNED_DIV_MEMORY_DATA_ADDR,4,2,&old));
    valid(s,14,2);cases++; /* Readonly operand is readable; no write is needed. */
    s=setup(0,100,7);s->cpu.reg[3]++;
    uint8_t *unaligned=jn_prepared_memory(&s->cpu,SIGNED_DIV_MEMORY_DATA_ADDR+1,4,1);assert(unaligned);
    uint32_t divisor=7;memcpy(unaligned,&divisor,4);valid(s,14,2);cases++;
    for(unsigned which=0;which<7;which++) {
        s=setup(0,100,7);unsigned expected=JN_PREPARED_ACCESS;
        if(which==0)assert(!jn_prepared_protect_memory(&s->cpu,SIGNED_DIV_MEMORY_DATA_ADDR,4,1,&old));
        else if(which==1)s->cpu.reg[3]=s->context.stack_base+STACK_SIZE-3-36;
        else if(which==2)s->cpu.reg[3]=UINT64_C(0x660000000000)-36;
        else if(which==3) {
            assert(!jn_prepared_protect_memory(&s->cpu,s->cpu.ip,3,0x40,&old));
            uint8_t *code=jn_prepared_memory(&s->cpu,s->cpu.ip+2,1,1);assert(code);*code^=1;
            expected=JN_PREPARED_CODE_CHANGED;
        } else if(which==4)assert(!jn_prepared_protect_memory(&s->cpu,s->cpu.ip,3,2,&old));
        else if(which==5)expected=JN_PREPARED_BUDGET;
        else { jn_prepared_session_cancel(s);expected=JN_PREPARED_CANCELLED; }
        rejected(s,expected,which==5);cases++;
    }
    const struct { uint32_t high,low,divisor; } faults[]={
        {0,100,0},{0,0x80000000U,1},{0x80000000U,0,UINT32_MAX},
        {UINT32_MAX,0x80000000U,UINT32_MAX},
    };
    for(unsigned n=0;n<sizeof(faults)/sizeof(*faults);n++) {
        rejected(setup(faults[n].high,faults[n].low,faults[n].divisor),JN_PREPARED_UNSUPPORTED,0);cases++;
    }
    printf("{\"realCoreCases\":%u,\"memoryPermissionsAndInstructionGuards\":true,\"readonlyAndUnalignedOperandReads\":true,"
           "\"rangeFaultsBudgetCancellationAndTerminalLatching\":true,\"explicitDivideFaultsBeforeMutation\":true,"
           "\"nondefaultFPControlsPreserved\":true,\"gameplay\":false}\n",cases);
}
