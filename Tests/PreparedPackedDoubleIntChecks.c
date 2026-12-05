/* Owned values and exact Intel bytes, separate from original game execution. */
#include "PreparedPE.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
#if defined(__x86_64__)
#include <xmmintrin.h>
#endif

static unsigned stopped;
int jn_prepared_stop(JNPreparedCPU *cpu,unsigned status,uint64_t target) {
    (void)cpu;assert(target==0);stopped=status;return 0;
}
#include "PackedDoubleIntForms.inc"

static uint64_t random_word(uint64_t *state) {
    *state^=*state<<13;*state^=*state>>7;*state^=*state<<17;return *state;
}

static void initialize(JNPreparedCPU *cpu,uint64_t *seed,unsigned sticky,uint8_t *external) {
    memset(cpu,0,sizeof(*cpu));
    for(unsigned r=0;r<16;r++) {
        cpu->reg[r]=random_word(seed);
        for(unsigned byte=0;byte<16;byte++)cpu->xmm[r][byte]=(uint8_t)random_word(seed);
    }
    cpu->ip=UINT64_C(0x1417fa18b);cpu->mxcsr=0x1f80U|sticky;
    cpu->flags=(uint32_t)random_word(seed);cpu->gs_base=UINT64_C(0x7ffa0000);
    cpu->x87_control=0x37f;cpu->data_address=UINT64_C(0x72001230);cpu->aux_address=UINT64_C(0x72004560);
    cpu->data=external;cpu->aux=external+64;cpu->data_bytes=32;cpu->aux_bytes=40;
    cpu->completed=(uint32_t)random_word(seed);cpu->context=(JNPreparedContext *)(void *)external;
}

#if defined(__x86_64__)
static unsigned oracle(unsigned form,const uint8_t source[16],const uint8_t destination[16],uint8_t output[16]) {
    uint64_t before,after;unsigned csr;
    if(!form) {
        __asm__ volatile("movdqu %4,%%xmm2;movdqu %5,%%xmm0;pushfq;popq %0;"
                         ".byte 0x66,0x0f,0xe6,0xc2;pushfq;popq %1;movdqu %%xmm0,%2;stmxcsr %3"
            : "=&r"(before),"=&r"(after),"=m"(*(uint8_t (*)[16])output),"=m"(csr)
            : "m"(*(const uint8_t (*)[16])source),"m"(*(const uint8_t (*)[16])destination)
            : "xmm0","xmm2","memory","cc");
    } else {
        __asm__ volatile("movdqu %4,%%xmm0;movdqu %5,%%xmm2;pushfq;popq %0;"
                         ".byte 0xf3,0x0f,0xe6,0xd0;pushfq;popq %1;movdqu %%xmm2,%2;stmxcsr %3"
            : "=&r"(before),"=&r"(after),"=m"(*(uint8_t (*)[16])output),"=m"(csr)
            : "m"(*(const uint8_t (*)[16])source),"m"(*(const uint8_t (*)[16])destination)
            : "xmm0","xmm2","memory","cc");
    }
    assert(before==after);return csr;
}
#endif

static void compare_one(JNPreparedCPU *cpu,unsigned form,unsigned n,uint8_t *external) {
    JNPreparedCPU expected=*cpu;uint8_t untouched[128];memcpy(untouched,external,sizeof(untouched));
    unsigned src=form ? 0:2,dst=form ? 2:0;
#if defined(__x86_64__)
    unsigned saved=_mm_getcsr();uint8_t hardware[16];
    _mm_setcsr(cpu->mxcsr);expected.mxcsr=oracle(form,cpu->xmm[src],cpu->xmm[dst],hardware);
    memcpy(expected.xmm[dst],hardware,16);
    unsigned host=0x1f80U|((n&3U)<<13)|((n&1U)?0x8040U:0U)|((n>>2)&63U);
    _mm_setcsr(host);stopped=0;
    assert((form ? from_integer(cpu):to_integer(cpu)) && !stopped);
    assert(_mm_getcsr()==host);_mm_setcsr(saved);
    assert(!memcmp(cpu,&expected,sizeof(expected)));
#else
    (void)expected;(void)src;(void)dst;(void)n;stopped=0;
    assert((form ? from_integer(cpu):to_integer(cpu)) && !stopped);
#endif
    assert(!memcmp(untouched,external,sizeof(untouched)));
}

int main(void) {
    uint64_t seed=UINT64_C(0x82ba741dc035196e);unsigned to_cases=0,from_cases=0,rejected=0;
    /* Endpoints, signed zero, tiny/subnormal/normal values, NaNs and the
     * asymmetric valid fractional neighborhood immediately below INT32_MIN. */
    const uint64_t edges[]={
        0,UINT64_C(0x8000000000000000),1,UINT64_C(0x8000000000000001),
        UINT64_C(0x000fffffffffffff),UINT64_C(0x800fffffffffffff),
        UINT64_C(0x0010000000000000),UINT64_C(0x8010000000000000),
        UINT64_C(0x3fdfffffffffffff),UINT64_C(0xbfdfffffffffffff),
        UINT64_C(0x3fefffffffffffff),UINT64_C(0xbfefffffffffffff),
        UINT64_C(0x3ff0000000000000),UINT64_C(0xbff0000000000000),
        UINT64_C(0x3ff8000000000000),UINT64_C(0xbff8000000000000),
        UINT64_C(0x3ff8000007784b2d),UINT64_C(0x41dfffffffc00000),
        UINT64_C(0x41dfffffffffffff),UINT64_C(0x41e0000000000000),
        UINT64_C(0x41e0000000000001),UINT64_C(0xc1dfffffffffffff),
        UINT64_C(0xc1e0000000000000),UINT64_C(0xc1e0000000000001),
        UINT64_C(0xc1e0000000100000),UINT64_C(0xc1e00000001fffff),
        UINT64_C(0xc1e0000000200000),UINT64_C(0xc1e0000000200001),
        UINT64_C(0x7fefffffffffffff),UINT64_C(0xffefffffffffffff),
        UINT64_C(0x7ff0000000000000),UINT64_C(0xfff0000000000000),
        UINT64_C(0x7ff8000000000000),UINT64_C(0xfff8000000000000),
        UINT64_C(0x7ff0000000000001),UINT64_C(0xfff0000000000001),
        UINT64_C(0x7fffffffffffffff),UINT64_C(0xffffffffffffffff)};
    const unsigned edge_count=sizeof(edges)/sizeof(*edges);
    _Alignas(16) uint8_t external[128];memset(external,0xa5,sizeof(external));
    for(unsigned sticky=0;sticky<64;sticky++)for(unsigned n=0;n<4096;n++) {
        JNPreparedCPU cpu;initialize(&cpu,&seed,sticky,external);uint64_t input[2];
        if(n<edge_count*edge_count) {
            input[0]=edges[n/edge_count];input[1]=edges[n%edge_count];
        } else if(n<edge_count*edge_count+2048) {
            unsigned exponent=n-edge_count*edge_count;
            input[0]=((uint64_t)exponent<<52)|(random_word(&seed)&UINT64_C(0xfffffffffffff));
            input[1]=input[0]|UINT64_C(0x8000000000000000);
        } else if(n==4095) {
            input[0]=UINT64_C(0x3ff8000007784b2d);input[1]=0;
        } else {
            input[0]=random_word(&seed);input[1]=random_word(&seed);
        }
        memcpy(cpu.xmm[2],input,16);compare_one(&cpu,0,n,external);to_cases++;
    }
    const uint32_t words[]={0,1,0xffffffffU,0x80000000U,0x7fffffffU,0x80000001U,
        0x1000000U,0x1000001U,0x1ffffffU,0x40000000U,0x40000001U,0xc0000001U};
    const unsigned word_count=sizeof(words)/sizeof(*words);
    for(unsigned sticky=0;sticky<64;sticky++)for(unsigned n=0;n<1024;n++) {
        JNPreparedCPU cpu;initialize(&cpu,&seed,sticky,external);uint32_t input[4];
        for(unsigned lane=0;lane<4;lane++)input[lane]=(uint32_t)random_word(&seed);
        if(n<word_count*word_count) { input[0]=words[n/word_count];input[1]=words[n%word_count]; }
        else if(n<word_count*word_count+32) {
            unsigned bit=n-word_count*word_count;input[0]=1U<<bit;input[1]=~input[0]+1U;
        }
        memcpy(cpu.xmm[0],input,16);cpu.ip=UINT64_C(0x1417fa197);compare_one(&cpu,1,n,external);from_cases++;
    }
    const unsigned controls[]={0x1fc0U,0x9f80U,0x3f80U,0x5f80U,0x7f80U,0xf80U,0x1f00U,0x11f80U};
    for(unsigned form=0;form<2;form++)for(unsigned sticky=0;sticky<64;sticky++)
        for(unsigned i=0;i<sizeof(controls)/sizeof(*controls);i++) {
            JNPreparedCPU cpu;initialize(&cpu,&seed,sticky,external);cpu.mxcsr=controls[i]|sticky;
            JNPreparedCPU before=cpu;stopped=0;
            assert(!(form ? from_integer(&cpu):to_integer(&cpu)) && stopped==JN_PREPARED_UNSUPPORTED);
            assert(!memcmp(&cpu,&before,sizeof(before)));rejected++;
        }
    printf("{\"toIntegerCases\":%u,\"fromIntegerCases\":%u,\"controlRejections\":%u,"
           "\"allStickyFlagCombinations\":64,\"allBinary64ExponentFields\":true,"
           "\"mixedExceptionalLanes\":true,\"upper64ZeroChecked\":true,"
           "\"fullCPUCompared\":true,\"hostMXCSRUnchanged\":true,\"gameplay\":false}\n",
           to_cases,from_cases,rejected);
}
