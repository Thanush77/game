/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Actual Intel DIV memory operand; the expected answer never uses JSNOW math. */
#include "PreparedPE.h"
#include <assert.h>
#include <setjmp.h>
#include <signal.h>
#include <stdio.h>
#include <string.h>
static unsigned stops,reads;
static uint64_t address,storage,stopped_target;
int jn_prepared_stop(JNPreparedCPU *cpu,unsigned status,uint64_t target) {
    (void)cpu;assert(status==JN_PREPARED_UNSUPPORTED);
    stops++;stopped_target=target;return 0;
}
uint8_t *jn_prepared_memory(JNPreparedCPU *cpu,uint64_t at,size_t bytes,int write) {
    (void)cpu;assert(at==address && bytes==8 && !write);reads++;
    return (uint8_t *)&storage;
}
static uint64_t prepared_read(const uint8_t *p,unsigned bytes) {
    uint64_t result=0;memcpy(&result,p,bytes);return result;
}
#include "memory-divide-forms.h"
static sigjmp_buf recovery;
static void divide_signal(int sig) { assert(sig==SIGFPE);siglongjmp(recovery,1); }
#define HARDWARE(NAME,DISP) \
static int NAME(uint64_t low,uint64_t high,uint64_t divisor,uint64_t *q,uint64_t *r) { \
    if(sigsetjmp(recovery,1))return 0; \
    __asm__ volatile("divq " #DISP "(%%rbx)" : "+a"(low),"+d"(high) \
                     : "b"((uintptr_t)&divisor-(uint64_t)(int64_t)(DISP)) : "cc","memory"); \
    *q=low;*r=high;return 1; \
}
HARDWARE(h0,488)
HARDWARE(h1,0)
HARDWARE(h2,-8)
HARDWARE(h3,2147483647)
HARDWARE(h4,-2147483648)
typedef int (*Hardware)(uint64_t,uint64_t,uint64_t,uint64_t *,uint64_t *);
int main(void) {
    assert(signal(SIGFPE,divide_signal)!=SIG_ERR);
    const Hardware hw[]={h0,h1,h2,h3,h4};
    const int64_t displacements[]={488,0,-8,2147483647,(-INT64_C(2147483647)-1)};
    uint64_t random=UINT64_C(0x354f123dabcd7001);unsigned valid=0,faults=0;
    for(unsigned f=0;f<5;f++)for(unsigned v=0;v<512;v++) {
        random^=random<<13;random^=random>>7;random^=random<<17;
        uint64_t low=random,high=random>>7,divisor=(random>>1)|1;
        switch(v%8) {
        case 0:low=268435456;high=0;divisor=8192;break;
        case 1:low=UINT64_MAX;high=0;divisor=1;break;
        case 2:low=UINT64_MAX;high=UINT64_MAX-1;divisor=UINT64_MAX;break;
        case 3:low=0;high=1;divisor=2;break;
        case 4:high=divisor;break;
        case 5:divisor=0;break;
        default:break;
        }
        JNPreparedCPU cpu={0};
        for(unsigned n=0;n<16;n++) {
            cpu.reg[n]=UINT64_C(0xfeed000000000000)+n;
            for(unsigned b=0;b<16;b++)cpu.xmm[n][b]=(uint8_t)(n*17+b);
        }
        cpu.ip=0x1000;cpu.flags=(v&1) ? 0xad7:0x402;cpu.mxcsr=0x1f80;cpu.x87_control=0x37f;
        address=UINT64_C(0x140004201);storage=divisor;
        cpu.reg[3]=address-(uint64_t)displacements[f];cpu.reg[0]=low;cpu.reg[2]=high;
        JNPreparedCPU expected=cpu;uint64_t q=0,r=0;
        int answer=hw[f](low,high,divisor,&q,&r);unsigned old=stops,old_reads=reads;
        assert(memory_divide_forms[f](&cpu)==answer && reads==old_reads+1);
        if(answer) { expected.reg[0]=q;expected.reg[2]=r;assert(stops==old);valid++; }
        else { assert(stops==old+1 && stopped_target==expected.ip);faults++; }
        assert(!memcmp(&cpu,&expected,sizeof(cpu)) && storage==divisor);
    }
    printf("{\"hardwareMemoryVectors\":2560,\"valid\":%u,\"actualIntelDivideFaults\":%u,"
           "\"signedDisp32Forms\":5,\"wholeCPUStateChecked\":true,\"memoryUnchanged\":true,"
           "\"undefinedIntelFlagsCompared\":false}\n",valid,faults);
}
