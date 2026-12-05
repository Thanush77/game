/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Independent Intel instruction oracle. Generated JSNOW helpers are included
 * separately; their arithmetic is never used to predict Intel's answer. */
#include "PreparedPE.h"
#include <assert.h>
#include <setjmp.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

static unsigned stops;
static uint64_t stopped_target;
int jn_prepared_stop(JNPreparedCPU *cpu,unsigned status,uint64_t target) {
    (void)cpu;
    assert(status==JN_PREPARED_UNSUPPORTED);
    stops++;stopped_target=target;return 0;
}
#include "consumer-forms.h"

static sigjmp_buf recovery;
static void divide_signal(int sig) {
    assert(sig==SIGFPE);siglongjmp(recovery,1);
}
static int hardware_idiv(uint32_t low,uint32_t high,uint32_t divisor,
                         uint32_t *quotient,uint32_t *remainder) {
    if(sigsetjmp(recovery,1))return 0;
    __asm__ volatile("idivl %%ecx" : "+a"(low),"+d"(high) : "c"(divisor) : "cc");
    *quotient=low;*remainder=high;return 1;
}
static uint64_t hardware_bsr(uint64_t source,unsigned *zero) {
    uint64_t destination=UINT64_C(0xff1234567890abcd);unsigned char flag;
    __asm__ volatile("bsrq %2,%0; sete %1" : "+r"(destination),"=qm"(flag) : "r"(source) : "cc");
    *zero=flag;return destination;
}
static uint64_t next_random(uint64_t *state) {
    *state^=*state<<13;*state^=*state>>7;*state^=*state<<17;return *state;
}
static JNPreparedCPU initial_cpu(unsigned vector) {
    JNPreparedCPU cpu={0};
    for(unsigned r=0;r<16;r++) {
        cpu.reg[r]=UINT64_C(0xabcd1234feed0000)+r;
        for(unsigned b=0;b<16;b++)cpu.xmm[r][b]=(uint8_t)(r*17+b);
    }
    cpu.ip=0x1000;cpu.flags=vector&1 ? 0xad7:0x402;
    cpu.data_address=0x1234;cpu.aux_address=0x5678;cpu.gs_base=0x7000;
    cpu.mxcsr=0x1f80;cpu.x87_control=0x37f;cpu.data_bytes=71;cpu.aux_bytes=93;
    return cpu;
}
int main(void) {
    assert(signal(SIGFPE,divide_signal)!=SIG_ERR);
    uint64_t random=UINT64_C(0x354f123dabcd7001);
    unsigned bsr_valid=0,bsr_zero=0,idiv_valid=0,idiv_fault=0;
    for(unsigned destination=0;destination<16;destination++)
    for(unsigned source_register=0;source_register<16;source_register++)
    for(unsigned v=0;v<96;v++) {
        uint64_t source=v<64 ? UINT64_C(1)<<v : next_random(&random);
        if(v==64)source=0;
        if(v==65)source=UINT64_MAX;
        if(v==66)source=0x1d1fffe0; /* captured original consumer's candidate */
        if(v==67)source=0x100000000;
        JNPreparedCPU cpu=initial_cpu(v);cpu.reg[source_register]=source;
        JNPreparedCPU expected=cpu;
        unsigned zero;uint64_t answer=hardware_bsr(source,&zero);
        expected.flags=(expected.flags&~0x40U)|(zero<<6);
        if(!zero){expected.reg[destination]=answer;bsr_valid++;}else bsr_zero++;
        unsigned previous=stops;
        assert(bsr_forms[destination][source_register](&cpu)==1 && stops==previous);
        /* Non-ZF flags and zero-source destination are undefined on Intel.
         * Their preservation here tests JSNOW's declared deterministic model. */
        assert(!memcmp(&cpu,&expected,sizeof(cpu)));
    }
    for(unsigned source_register=0;source_register<16;source_register++)
    for(unsigned v=0;v<384;v++) {
        uint32_t low=(uint32_t)next_random(&random),high=(uint32_t)next_random(&random);
        uint32_t divisor=(uint32_t)next_random(&random);
        switch(v) {
        case 0:low=0;high=0;divisor=1;break;
        case 1:low=9;high=0;divisor=4;break;
        case 2:low=UINT32_MAX-8;high=UINT32_MAX;divisor=4;break;
        case 3:low=9;high=0;divisor=UINT32_MAX-3;break;
        case 4:low=UINT32_MAX-8;high=UINT32_MAX;divisor=UINT32_MAX-3;break;
        case 5:low=0x7fffffff;high=0;divisor=1;break;
        case 6:low=0x80000000;high=UINT32_MAX;divisor=1;break;
        case 7:low=0x80000000;high=UINT32_MAX;divisor=UINT32_MAX;break;
        case 8:low=0;high=0x80000000;divisor=UINT32_MAX;break;
        case 9:low=1;high=0;divisor=0;break;
        case 10:low=UINT32_MAX;high=0x7fffffff;divisor=1;break;
        case 11:low=0;high=1;divisor=2;break;
        case 12:low=0;high=UINT32_MAX;divisor=2;break;
        case 13:low=0;high=0;divisor=0x80000000;break;
        case 14:low=0x80000000;high=UINT32_MAX;divisor=0x80000000;break;
        default:
            if(v>=32 && v<=144){low=16304;high=0;divisor=v-16;}
            else if(v&1)high=(low&0x80000000) ? UINT32_MAX:0;
            break;
        }
        JNPreparedCPU cpu=initial_cpu(v);
        cpu.reg[0]=(UINT64_C(0xa1b2c3d4)<<32)|low;
        cpu.reg[2]=(UINT64_C(0xfedcba98)<<32)|high;
        if(source_register!=0 && source_register!=2)
            cpu.reg[source_register]=(UINT64_C(0xd00df00d)<<32)|divisor;
        JNPreparedCPU expected=cpu;
        uint32_t quotient=0,remainder=0;
        int successful=hardware_idiv((uint32_t)cpu.reg[0],(uint32_t)cpu.reg[2],
                                     (uint32_t)cpu.reg[source_register],&quotient,&remainder);
        unsigned previous=stops;
        assert(idiv_forms[source_register](&cpu)==successful);
        if(successful) {
            expected.reg[0]=quotient;expected.reg[2]=remainder;idiv_valid++;
            assert(stops==previous);
        } else {
            idiv_fault++;assert(stops==previous+1 && stopped_target==expected.ip);
        }
        /* Intel arithmetic flags after IDIV are undefined; unchanged flags
         * qualify JSNOW's deterministic policy rather than Intel equivalence. */
        assert(!memcmp(&cpu,&expected,sizeof(cpu)));
    }
    printf("{\"bsrHardwareVectors\":24576,\"bsrNonzeroResults\":%u,\"bsrZeroFlagCases\":%u,"
           "\"bsrRegisterPairs\":256,\"idivHardwareVectors\":6144,\"idivValidResults\":%u,"
           "\"actualIntelDivideFaults\":%u,\"all16DivisorRegisters\":true,"
           "\"wholeCPUModelStateChecked\":true,\"upper32Cleared\":true,"
           "\"undefinedIntelFlagsOrDestinationsCompared\":false,\"guestExceptionDelivery\":false}\n",
           bsr_valid,bsr_zero,idiv_valid,idiv_fault);
    return 0;
}
